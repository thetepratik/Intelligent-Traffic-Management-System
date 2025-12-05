import os
import json
import cv2
import numpy as np
import easyocr
from ultralytics import YOLO

# ------------- CONFIG -------------
IMAGE_FOLDER = "images"
LANE_FILES = {
    "North": "newnorth.jpg",
    "East":  "newwest.jpg",
    "South": "newsouth.jpg",
    "West":  "newwest.jpg"
}
OUTPUT_FILE = "traffic_counts.txt"
# ----------------------------------

print("Loading YOLOv8x model...")
model = YOLO("yolov8x.pt")

reader = easyocr.Reader(['en'])   # OCR engine

# YOLO classes considered vehicles
vehicle_keywords = ["car", "truck", "bus", "motorcycle", "van", "auto", "autorickshaw"]


def detect_image(path):
    img = cv2.imread(path)
    if img is None:
        print("⚠ Cannot read:", path)
        return 0, 0, None

    results = model(img)[0]

    vehicle_count = 0
    emergency_level = 0
    emergency_label = None

    # ---------------------------
    # PART 1 — YOLO vehicle counting
    # ---------------------------
    for box in results.boxes:
        cls = results.names[int(box.cls[0])].lower()
        if any(v in cls for v in vehicle_keywords):
            vehicle_count += 1

    # ---------------------------
    # PART 2 — CROPPED OCR on vehicle bounding boxes
    # ---------------------------
    for box in results.boxes:
        cls = results.names[int(box.cls[0])].lower()

        # YOLO mislabels ambulances as van/truck/bus — so check these
        if ("truck" in cls) or ("van" in cls) or ("bus" in cls) or ("car" in cls):

            x1, y1, x2, y2 = map(int, box.xyxy[0])
            crop = img[y1:y2, x1:x2]

            if crop.size == 0:
                continue

            # enlarge crop for better OCR
            crop_big = cv2.resize(crop, None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)
            gray = cv2.cvtColor(crop_big, cv2.COLOR_BGR2GRAY)

            # threshold to read text clearly
            thresh = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY_INV, 11, 2
            )

            # OCR inside bounding box
            ocr_result = reader.readtext(thresh, detail=0)
            text = " ".join([t.lower() for t in ocr_result])

            # strong matches
            if ("ambulance" in text) or ("ambul" in text):
                return vehicle_count, 3, "ambulance"

            # fuzzy matches (OCR usually reads partial characters)
            if "amb" in text:
                return vehicle_count, 3, "ambulance"

            # many Indian ambulances show "FORCE" — detect that too
            if "force" in text:
                return vehicle_count, 3, "ambulance"

    # ---------------------------
    # PART 3 — Emergency light (red + blue) detector
    # ---------------------------
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

    red_mask = cv2.inRange(hsv, (0, 80, 80), (10, 255, 255))
    blue_mask = cv2.inRange(hsv, (100, 120, 100), (140, 255, 255))

    if np.sum(red_mask > 0) > 2000 and np.sum(blue_mask > 0) > 2000:
        return vehicle_count, 2, "emergency_lights"

    return vehicle_count, 0, None


def process_folder():
    density = {}
    emergency_info = None

    for lane, fname in LANE_FILES.items():
        path = os.path.join(IMAGE_FOLDER, fname)

        count, level, label = detect_image(path)
        density[lane] = count

        print(f"{lane}: vehicles={count}, emergency='{label}', level={level}")

        # choose highest-level emergency lane
        if level > 0:
            if (emergency_info is None) or (level > emergency_info["level"]):
                emergency_info = {"lane": lane, "level": level, "label": label}

    out = {"density": density, "emergency": emergency_info}

    with open(OUTPUT_FILE, "w") as f:
        json.dump(out, f)

    print("\n✔ Saved:", OUTPUT_FILE)
    print(out)


if __name__ == "__main__":
    process_folder()

