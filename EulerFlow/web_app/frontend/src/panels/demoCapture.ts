type CaptureDevices = MediaDevices & {
  setCaptureHandleConfig?: (config: {handle: string; permittedOrigins: string[]}) => void;
};
type CaptureTrack = MediaStreamTrack & { getCaptureHandle?: () => {handle: string} | null };

declare global {
  interface Window {
    eulerRecordings: {
      create: (status: (message: string) => void) => {
        write: (kind: 'photo' | 'video', blob: Blob, name?: string) => void;
      };
      list: (element: HTMLElement) => void;
    };
  }
}

export async function startCapture(onVideo: (blob: Blob) => void, onError: (message: string) => void,
  onChunk: (blob: Blob) => void) {
  const devices: CaptureDevices = navigator.mediaDevices;
  if (!devices?.getDisplayMedia || !window.MediaRecorder) throw Error('请在 Chrome 本机页面开启录制');
  const handle = crypto.randomUUID();
  devices.setCaptureHandleConfig?.({ handle, permittedOrigins: [location.origin] });
  const options = {
    video: { frameRate: 24 }, audio: false, preferCurrentTab: true,
    selfBrowserSurface: 'include', surfaceSwitching: 'exclude', monitorTypeSurfaces: 'exclude',
  };
  const stream = await devices.getDisplayMedia(options);
  const video = document.createElement('video');
  const close = () => {
    stream.getTracks().forEach(track => track.stop());
    video.srcObject = null;
  };
  try {
    const track: CaptureTrack = stream.getVideoTracks()[0];
    if (track.getSettings().displaySurface !== 'browser' ||
        (devices.setCaptureHandleConfig && track.getCaptureHandle && track.getCaptureHandle()?.handle !== handle)) {
      throw Error('请选择当前 EulerFlow 标签页');
    }
    video.muted = true;
    video.srcObject = stream;
    await video.play();
    const recorder = new MediaRecorder(stream, { mimeType: 'video/webm', videoBitsPerSecond: 4000000 });
    const chunks: Blob[] = [];
    const stop = () => { if (recorder.state !== 'inactive') recorder.stop(); };
    track.onended = stop;
    recorder.ondataavailable = e => {
      if (e.data.size) { chunks.push(e.data); onChunk(e.data); }
    };
    recorder.onerror = () => onError('录制中断，请检查已生成的视频');
    recorder.onstop = () => {
      close();
      onVideo(new Blob(chunks, { type: 'video/webm' }));
    };
    recorder.start(2000);
    return {
      stop,
      screenshot(callback: (blob: Blob) => void) {
        if (!video.videoWidth || recorder.state !== 'recording') return;
        const canvas = document.createElement('canvas');
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        canvas.getContext('2d')?.drawImage(video, 0, 0);
        canvas.toBlob(blob => { if (blob) callback(blob); }, 'image/jpeg', 0.94);
      },
    };
  } catch (error) {
    close();
    throw error;
  }
}
