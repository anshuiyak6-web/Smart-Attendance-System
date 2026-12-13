"""Checks that the libraries and the FaceNet model work on this computer."""
import sys

print("Python:", sys.version.split()[0])

import cv2
import flask  # noqa: F401
import numpy as np
import torch
from facenet_pytorch import MTCNN, InceptionResnetV1

print("OpenCV:", cv2.__version__, "| NumPy:", np.__version__, "| Torch:", torch.__version__)

print("Loading face detector and FaceNet (first run downloads about 110 MB)...")
MTCNN(image_size=160)
model = InceptionResnetV1(pretrained="vggface2").eval()

with torch.no_grad():
    embedding = model(torch.zeros(1, 3, 160, 160))

assert embedding.shape == (1, 512), "Unexpected embedding size"
print("SUCCESS: FaceNet produced a 512-number embedding.")
