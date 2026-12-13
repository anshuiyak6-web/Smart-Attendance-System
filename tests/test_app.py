from app import create_app
from config import Config

class FakeEngine:  # test double only; the real app always uses FaceNet
    def embed(self, frame):
        return {"a": [1.0, 0.0], "b": [0.0, 1.0]}[frame]

def test_flow(tmp_path):
    class TestConfig(Config):
        SECRET_KEY = "test"
        DB_PATH = str(tmp_path / "t.db")
    client = create_app(TestConfig, FakeEngine()).test_client()
    assert client.get("/").status_code == 302
    with client.session_transaction() as s:
        s["admin"], s["csrf"] = 1, "t"
    for page in ("/", "/register", "/students", "/live", "/export"):
        assert client.get(page).status_code == 200
    head = {"X-CSRF-Token": "t"}
    student = dict(name="Test", roll_number="1", department="CS", semester="3",
                   email="t@x.in", consent="on", frames=["a"] * 3)
    send = lambda url, body: client.post(url, json=body, headers=head).get_json()["message"]
    assert "registered" in send("/api/register", student)
    assert "Attendance marked" in send("/api/recognize", {"frame": "a"})
    assert "Already marked" in send("/api/recognize", {"frame": "a"})
    assert "Unknown" in send("/api/recognize", {"frame": "b"})
    assert client.post("/api/recognize", json={"frame": "a"}).status_code == 400
