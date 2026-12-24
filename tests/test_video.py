import av
from PIL import Image

from camtrack.video import VideoReader
from camtrack.rtsp_proxy import RtspProxy


def test_reads_frames_in_order(tmp_path):
    path = str(tmp_path / "clip.mp4")
    with av.open(path, "w") as out:
        stream = out.add_stream("mpeg4", rate=10)
        stream.width, stream.height, stream.pix_fmt = 64, 48, "yuv420p"
        for _ in range(10):
            out.mux(stream.encode(av.VideoFrame.from_image(Image.new("RGB", (64, 48), "red"))))
        out.mux(stream.encode())
    class FakeProxy(RtspProxy):
        def start(self): pass
        def url(self, path="onvif1"): return path_str
    path_str = str(tmp_path / "clip.mp4")
    reader = VideoReader(proxy=FakeProxy(lambda: None), fps=1000, options={})

    first, jpeg = reader.next_frame()
    second, _ = reader.next_frame(first)
    assert jpeg.startswith(b"\xff\xd8") and second > first
