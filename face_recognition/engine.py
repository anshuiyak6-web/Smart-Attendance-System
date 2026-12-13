"""Real face pipeline: MTCNN (detect + align) then FaceNet (512-number embedding)."""
import base64
import io

class FaceEngine:
    def __init__(self):
        import torch
        from facenet_pytorch import MTCNN, InceptionResnetV1
        self.torch = torch
        self.detector = MTCNN(image_size=160, margin=14)
        self.model = InceptionResnetV1(pretrained="vggface2").eval()

    def embed(self, data_url):
        """Embedding of the largest face in a webcam frame, or None."""
        from PIL import Image
        raw = base64.b64decode(data_url.split(",", 1)[1])
        image = Image.open(io.BytesIO(raw)).convert("RGB")
        face, probability = self.detector(image, return_prob=True)
        if face is None or probability < 0.70:
            return None
        with self.torch.no_grad():
            vector = self.model(face.unsqueeze(0))[0]
        return (vector / vector.norm()).tolist()

def best_match(vector, rows, threshold):
    """rows: (student_id, embedding). Returns (student_id or None, cosine score)."""
    best_id, best = None, -1.0
    for student_id, known in rows:
        score = sum(a * b for a, b in zip(vector, known))
        if score > best:
            best_id, best = student_id, score
    return (best_id if best >= threshold else None), best
