"""Parse CVAT video 1.1 XML into legacy labels plus loss-aware metadata."""
import os
import pickle
import xml.etree.ElementTree as ET
import numpy as np


def _track_attributes(track):
    return {a.get("name", ""): (a.text or "").strip() for a in track.findall("attribute")}


def _shape_attributes(shape):
    """Preserve non-geometric CVAT shape attributes as their original strings."""
    geometry_fields = {"frame", "label", "points", "cx", "cy", "rx", "ry"}
    return {key: value for key, value in shape.attrib.items()
            if key not in geometry_fields}


def _point_values(shape):
    raw = shape.get("points", "")
    values = [float(v) for v in raw.split(",") if v.strip()]
    if len(values) != 2:
        raise ValueError("CVAT skeleton point must contain exactly x,y coordinates")
    if not all(np.isfinite(value) for value in values):
        raise ValueError("CVAT point coordinates must be finite")
    outside = shape.get("outside", "0") == "1"
    occluded = shape.get("occluded", "0") == "1"
    visibility = "outside" if outside else ("occluded" if occluded else "visible")
    return values, visibility, outside, occluded


def _point_series(container, status_container, name, total_frames):
    if name not in container:
        container[name] = np.zeros((total_frames, 2), dtype=float)
        status_container[name] = np.full(total_frames, "not_annotated", dtype=object)
    return container[name], status_container[name]


def _write_point(container, status_container, name, frame, shape, total_frames):
    if frame < 0 or frame >= total_frames:
        raise ValueError("CVAT frame %d outside [0, %d)" % (frame, total_frames))
    values, visibility, outside, occluded = _point_values(shape)
    coords, statuses = _point_series(container, status_container, name, total_frames)
    coords[frame] = values[:2]
    statuses[frame] = visibility
    return values, visibility, outside, occluded


def parse_cvat_xml(xml_path, total_frames):
    """Parse tracks while preserving visibility, track identity and all ball tracks.

    Historical fields (skel, rack, court, ball, face, ballc, contacts) remain
    available for the existing analysis pipeline. Parallel status maps and
    per-track collections are additive and do not replace the legacy arrays.
    """
    root = ET.parse(xml_path).getroot()
    if root.tag != "annotations":
        raise ValueError("Expected a CVAT video 1.1 <annotations> document")

    out = {
        "total_frames": int(total_frames),
        "court": {}, "court_status": {}, "court_tracks": {},
        "skel": {}, "skel_status": {},
        "rack": {}, "rack_status": {},
        "ball": {}, "ball_status": {}, "ball_tracks": {},
        "ballc": {}, "ballc_status": {}, "ballc_shape_attributes": {},
        "ball_center_tracks": {},
        "face": {}, "face_status": {}, "face_tracks": {},
        "contacts": [], "visible_contacts": [], "contact_status": [], "contact_tracks": [],
        "frame_tags": [],
        "player_tracks": {}, "racket_tracks": {},
        "track_metadata": [], "source_format": "CVAT for video 1.1",
        "source_coordinate_space": "original_image_px",
        "legacy_coordinate_space": "original_image_px",
        "legacy_transform": {"scale": 1.0, "horizontal_mirror": False},
    }
    # CVAT video tags are frame-level annotations, not temporal tracks.
    # Preserve them losslessly; interval-phase interpretation belongs to an
    # explicit downstream mapping policy.
    for tag in root.findall("tag"):
        frame_value = tag.get("frame")
        if frame_value is None:
            raise ValueError("CVAT frame tag is missing its frame index")
        frame = int(frame_value)
        if frame < 0 or frame >= total_frames:
            raise ValueError("CVAT frame tag %d outside [0, %d)" % (frame, total_frames))
        out["frame_tags"].append({
            "label": tag.get("label", ""),
            "frame": frame,
            "source": tag.get("source"),
            "group": tag.get("group"),
            "xml_attributes": dict(tag.attrib),
            "attributes": _track_attributes(tag),
        })

    first_player = first_racket = first_court = True

    for track_index, track in enumerate(root.findall("track")):
        label = track.get("label", "")
        track_id = str(track.get("id", track_index))
        attrs = _track_attributes(track)
        out["track_metadata"].append({
            "track_id": track_id, "label": label, "attributes": attrs
        })

        if label == "P_player_skeleton":
            player = {"track_id": track_id, "label": label, "attributes": attrs,
                      "keypoints": {}, "visibility": {}, "occlusion_flags": {},
                      "shape_attributes": {}, "keypoint_order_by_frame": {}}
            seen_skeleton_frames = set()
            for skeleton in track.findall("skeleton"):
                frame = int(skeleton.get("frame"))
                if frame in seen_skeleton_frames:
                    raise ValueError("Duplicate player skeleton shape for frame %d in track %s" % (frame, track_id))
                seen_skeleton_frames.add(frame)
                frame_point_names = []
                for point in skeleton.findall("points"):
                    name = point.get("label", "")
                    if not name:
                        raise ValueError("Player skeleton point is missing its label in track %s frame %d" % (track_id, frame))
                    if name in frame_point_names:
                        raise ValueError("Duplicate player skeleton point %r in track %s frame %d" % (name, track_id, frame))
                    frame_point_names.append(name)
                    values, visibility, outside, occluded = _point_values(point)
                    if frame < 0 or frame >= total_frames:
                        raise ValueError("CVAT frame %d outside [0, %d)" % (frame, total_frames))
                    a, st = _point_series(player["keypoints"], player["visibility"], name, total_frames)
                    a[frame], st[frame] = values[:2], visibility
                    player["occlusion_flags"].setdefault(name, {})[frame] = {
                        "outside": outside, "occluded": occluded
                    }
                    player["shape_attributes"].setdefault(name, {})[frame] = _shape_attributes(point)
                    player["keypoint_order_by_frame"][frame] = frame_point_names.copy()
                    if first_player:
                        _write_point(out["skel"], out["skel_status"], name,
                                     frame, point, total_frames)
            out["player_tracks"][track_id] = player
            first_player = False

        elif label == "R_racket_skeleton":
            racket = {"track_id": track_id, "label": label, "attributes": attrs,
                      "keypoints": {}, "visibility": {}, "shape_attributes": {}}
            for skeleton in track.findall("skeleton"):
                frame = int(skeleton.get("frame"))
                for point in skeleton.findall("points"):
                    name = point.get("label", "")
                    values, visibility, outside, occluded = _point_values(point)
                    if frame < 0 or frame >= total_frames:
                        raise ValueError("CVAT frame %d outside [0, %d)" % (frame, total_frames))
                    a, st = _point_series(racket["keypoints"], racket["visibility"], name, total_frames)
                    a[frame], st[frame] = values[:2], visibility
                    racket["shape_attributes"].setdefault(name, {})[frame] = _shape_attributes(point)
                    if first_racket:
                        _write_point(out["rack"], out["rack_status"], name,
                                     frame, point, total_frames)
            out["racket_tracks"][track_id] = racket
            first_racket = False

        elif label == "C_structured_court":
            court_track = {"track_id": track_id, "label": label, "attributes": attrs,
                           "keypoints": {}, "visibility": {}, "shape_attributes": {}}
            for skeleton in track.findall("skeleton"):
                frame = int(skeleton.get("frame"))
                for point in skeleton.findall("points"):
                    name = point.get("label", "")
                    values, visibility, outside, occluded = _point_values(point)
                    if frame < 0 or frame >= total_frames:
                        raise ValueError("CVAT frame %d outside [0, %d)" % (frame, total_frames))
                    coords, statuses = _point_series(court_track["keypoints"], court_track["visibility"], name, total_frames)
                    coords[frame], statuses[frame] = values[:2], visibility
                    court_track["shape_attributes"].setdefault(name, {})[frame] = _shape_attributes(point)
                    if first_court and frame == 0:
                        out["court"][name] = np.asarray(values[:2], dtype=float)
                        out["court_status"][name] = visibility
            out["court_tracks"][track_id] = court_track
            first_court = False

        elif label == "B_ball":
            track_ball, track_status, track_shape_attributes = {}, {}, {}
            for ellipse in track.findall("ellipse"):
                frame = int(ellipse.get("frame"))
                if frame < 0 or frame >= total_frames:
                    raise ValueError("CVAT frame %d outside [0, %d)" % (frame, total_frames))
                outside = ellipse.get("outside", "0") == "1"
                occluded = ellipse.get("occluded", "0") == "1"
                track_ball[frame] = (
                    float(ellipse.get("cx")), float(ellipse.get("cy")),
                    float(ellipse.get("rx")), float(ellipse.get("ry")), int(outside)
                )
                track_status[frame] = "outside" if outside else ("occluded" if occluded else "visible")
                track_shape_attributes[frame] = _shape_attributes(ellipse)
            out["ball_tracks"][track_id] = {
                "track_id": track_id, "label": label, "attributes": attrs,
                "ellipses": track_ball, "visibility": track_status,
                "shape_attributes": track_shape_attributes
            }

        elif label == "R_racket_face":
            face_track = {"track_id": track_id, "label": label, "attributes": attrs,
                          "ellipses": {}, "visibility": {}, "shape_attributes": {}}
            for ellipse in track.findall("ellipse"):
                frame = int(ellipse.get("frame"))
                if frame < 0 or frame >= total_frames:
                    raise ValueError("CVAT frame %d outside [0, %d)" % (frame, total_frames))
                outside = ellipse.get("outside", "0") == "1"
                occluded = ellipse.get("occluded", "0") == "1"
                out["face"][frame] = (
                    float(ellipse.get("cx")), float(ellipse.get("cy")),
                    float(ellipse.get("rx")), float(ellipse.get("ry")),
                    float(ellipse.get("rotation", "0"))
                )
                out["face_status"][frame] = "outside" if outside else ("occluded" if occluded else "visible")
                face_track["ellipses"][frame] = out["face"][frame]
                face_track["visibility"][frame] = out["face_status"][frame]
                face_track["shape_attributes"][frame] = _shape_attributes(ellipse)
            out["face_tracks"][track_id] = face_track

        elif label == "B_ball_center":
            center_track = {"track_id": track_id, "label": label, "attributes": attrs,
                            "points": {}, "visibility": {}, "shape_attributes": {}}
            for point in track.findall("points"):
                frame = int(point.get("frame"))
                values, visibility, outside, occluded = _point_values(point)
                if frame < 0 or frame >= total_frames:
                    raise ValueError("CVAT frame %d outside [0, %d)" % (frame, total_frames))
                center_track["points"][frame] = values[:2]
                center_track["visibility"][frame] = visibility
                center_track["shape_attributes"][frame] = _shape_attributes(point)
                # Backward-compatible single-track view; canonical export uses all tracks.
                out["ballc"][frame] = values[:2]
                out["ballc_status"][frame] = visibility
                out["ballc_shape_attributes"][frame] = _shape_attributes(point)
            out["ball_center_tracks"][track_id] = center_track

        elif label.startswith("B_contact"):
            for point in track.findall("points"):
                frame = int(point.get("frame"))
                values, visibility, outside, occluded = _point_values(point)
                if frame < 0 or frame >= total_frames:
                    raise ValueError("CVAT frame %d outside [0, %d)" % (frame, total_frames))
                if not outside:
                    out["contacts"].append((label, frame, values[:2]))
                if visibility == "visible":
                    # Only directly visible contact points may guide ball-track selection.
                    # Keep all non-outside contacts in the legacy list for provenance.
                    out["visible_contacts"].append((label, frame, values[:2]))
                shape_attrs = _shape_attributes(point)
                out["contact_status"].append({
                    "label": label, "frame": frame, "visibility": visibility,
                    "outside": outside, "occluded": occluded, "track_id": track_id,
                    "track_attributes": attrs, "shape_attributes": shape_attrs
                })
                out["contact_tracks"].append({
                    "label": label, "track_id": track_id, "track_attributes": attrs,
                    "frame": frame, "point": values[:2], "visibility": visibility,
                    "shape_attributes": shape_attrs
                })

    contacts = [c for c in out["visible_contacts"] if c[0] == "B_contact_racket"]
    if contacts:
        contact_frame, (cx, cy) = contacts[0][1], contacts[0][2]
        distances = {}
        for track_id, item in out["ball_tracks"].items():
            b = item["ellipses"].get(contact_frame)
            if b is not None and item["visibility"].get(contact_frame) == "visible":
                distances[track_id] = float(np.hypot(b[0] - cx, b[1] - cy))
        if distances:
            selected = min(distances, key=distances.get)
            out["ball"] = out["ball_tracks"][selected]["ellipses"]
            out["ball_status"] = out["ball_tracks"][selected]["visibility"]
            print("serve ball track", selected, "dist to contact point %.1f px" % distances[selected])
    elif out["ball_tracks"]:
        selected = next(iter(out["ball_tracks"]))
        out["ball"] = out["ball_tracks"][selected]["ellipses"]
        out["ball_status"] = out["ball_tracks"][selected]["visibility"]
    return out


def main():
    job = os.environ["REEL_JOB"]
    jc = __import__("json").load(open(os.path.join(job, "job.json")))
    parsed = parse_cvat_xml(jc["labels_xml"], int(jc["T_lab"]))
    with open(jc["labels_pkl"], "wb") as stream:
        pickle.dump(parsed, stream)
    print(parsed["contacts"], len(parsed["court"]), list(parsed["skel"])[:3],
          list(parsed["rack"]))


if __name__ == "__main__":
    main()
