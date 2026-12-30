import cv2
import numpy as np
from PIL import Image
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

class FastImageFinderParallel:
    def __init__(self, image_paths, threshold=0.95, max_workers=None, DEBUG=False):
        """
        image_paths : list of file paths to template images
        threshold   : matching threshold (0-1, higher = stricter match)
        region      : optional (left, top, width, height) tuple for faster search
        max_workers : number of threads (defaults to CPU count)
        """
        self.image_paths = image_paths
        self.templates = [
            cv2.imread(path, cv2.IMREAD_COLOR) for path in image_paths
        ]
        if any(t is None for t in self.templates):
            raise FileNotFoundError("One or more template image paths are invalid.")

        self.threshold = threshold
        self.max_workers = max_workers
        self.DEBUG = DEBUG
        
    def _match_one(self, screen, template, path):
        """Return (path, boxes) for one template. boxes is empty if no match."""
        res = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
        h, w = template.shape[:2]

        ys, xs = np.where(res >= self.threshold)
        order = np.argsort(res[ys, xs])[::-1]  # best scores first

        boxes = []
        if self.DEBUG:
            for x, y in zip(xs[order].tolist(), ys[order].tolist()):
                if all(abs(x - bx) >= w / 2 or abs(y - by) >= h / 2 for bx, by, _, _, _ in boxes):
                    boxes.append((x, y, w, h, float(res[y, x])))
        return path, boxes

    def find_matches(self, screenshot):
        """Return (matched_paths, annotated_screenshot)."""
        screen = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            results = list(executor.map(
                lambda args: self._match_one(screen, *args),
                zip(self.templates, self.image_paths)
            ))

        # Draw after all matching is done, so boxes can't affect other matches
        if self.DEBUG:
            annotated = screen.copy()
            matched = []
            for path, boxes in results:
                if not boxes:
                    continue
                matched.append(path)
                for x, y, w, h, score in boxes:
                    cv2.rectangle(annotated, (x, y), (x + w, y + h), (0, 0, 255), 2)
                    label = f"{Path(path).stem} {score:.1%}"
                    font, scale = cv2.FONT_HERSHEY_SIMPLEX, 0.5
                    (tw, th), base = cv2.getTextSize(label, font, scale, 1)
                    pad = 3

                    # Above the match, or inside its top edge if there's no room
                    top = y - th - base - 2 * pad
                    if top < 0:
                        top = y
                    left = max(0, min(x, annotated.shape[1] - tw - 2 * pad))

                    # Darken the background to 40% brightness
                    roi = annotated[top:top + th + base + 2 * pad,
                                    left:left + tw + 2 * pad]
                    roi[:] = (roi * 0.4).astype(np.uint8)

                    cv2.putText(annotated, label, (left + pad, top + pad + th),
                                font, scale, (255, 255, 255), 1, cv2.LINE_AA)

            return matched, Image.fromarray(cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB))
        else:
            return matched, None