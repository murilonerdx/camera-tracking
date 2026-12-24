import av
from PIL import Image

from camtrack.credentials import Credentials
from camtrack.video import VideoReader, stream_url


def test_password_symbols_are_escaped():
    assert stream_url("h", Credentials("admin", "@a:b/c")) == "rtsp://admin:%40a%3Ab%2Fc@h:554/onvif1"


def test_reads_frames_in_order(tmp_path):
    path = str(tmp_path / "clip.mp4")
    with av.open(path, "w") as out:
        stream = out.add_stream("mpeg4", rate=10)
        stream.width, stream.height, stream.pix_fmt = 64, 48, "yuv420p"
        for _ in range(10):
            out.mux(stream.encode(av.VideoFrame.from_image(Image.new("RGB", (64, 48), "red"))))
        out.mux(stream.encode())
    reader = VideoReader(lambda: path, options={}, fps=1000)
    first, jpeg = reader.next_frame()
    second, _ = reader.next_frame(first)
    assert jpeg.startswith(b"\xff\xd8") and second > first
