from pathlib import Path
import subprocess,imageio_ffmpeg,cv2,os
pic=Path(__file__).resolve().parents[3]/'images'/'厨房火灾'/'终版验收'
seq=pic/'sequence'
assert all((seq/('loop%04d.png'%i)).exists() for i in range(1,289))
out=pic/'锅灶烟火_12秒.mp4'
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-framerate','24','-start_number','1','-i',str(seq/'loop%04d.png'),'-frames:v','288','-c:v','libx264','-preset','medium','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(out)],check=True)
cap=cv2.VideoCapture(str(out))
print(out,cap.isOpened(),cap.get(cv2.CAP_PROP_FRAME_COUNT),cap.get(cv2.CAP_PROP_FPS),out.stat().st_size)
assert cap.isOpened() and cap.get(cv2.CAP_PROP_FRAME_COUNT)==288 and cap.get(cv2.CAP_PROP_FPS)==24
cap.release()
