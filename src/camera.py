import time
import cv2
from src.config import CAM_INDEX


_MAX_RETRIES  = 30    
_RETRY_SLEEP  = 0.05  


def probe_camera() -> tuple[bool, str]:
    try:
        cap = cv2.VideoCapture(CAM_INDEX)
        if not cap.isOpened():
            return False, (
                f"Could not open camera at index {CAM_INDEX}.\n"
            )
        got_frame = False
        for attempt in range(_MAX_RETRIES):
            ret, frame = cap.read()
            if ret and frame is not None and frame.size > 0:
                got_frame = True
                break
            time.sleep(_RETRY_SLEEP)

        cap.release()

        if not got_frame:
            return False, (
                f"Camera at index {CAM_INDEX} opened but returned no valid frames "
                f"after {_MAX_RETRIES} retries.\n"
                
            )

        return True, "OK"

    except Exception as e:
        return False, f"Camera probe error: {e}"

