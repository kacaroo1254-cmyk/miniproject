from miniproject.domain.models.detection import Detection
from miniproject.domain.models.frame import Frame


def render_detections(frame: Frame, detections: tuple[Detection, ...]) -> Frame:
    if not detections:
        return frame
    from ultralytics.utils.plotting import Annotator, colors

    annotator = Annotator(frame.copy(), example="".join(item.label for item in detections))
    for item in reversed(detections):
        annotator.box_label(item.bbox, f"{item.label} {item.confidence:.2f}", color=colors(item.class_id, True))
    return annotator.result()
