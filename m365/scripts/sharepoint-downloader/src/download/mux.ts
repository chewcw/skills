// Wrapper: runs mux-worker.mjs in a node:worker_threads Worker.
// Port of upstream content.js muxTracks worker plumbing (blob-URL worker in
// the browser becomes a file-based worker in Node).
import { Worker } from "node:worker_threads";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));

export function muxTracks(
  videoChunks: ArrayBuffer[],
  audioChunks: ArrayBuffer[],
  onProgress?: (done: number, total: number, text: string) => void
): Promise<Uint8Array> {
  return new Promise((resolve, reject) => {
    const worker = new Worker(join(here, "mux-worker.mjs"));
    worker.on("message", (msg: any) => {
      if (msg.progress) {
        onProgress?.(msg.progress.done, msg.progress.total, msg.progress.text);
      } else if (msg.error) {
        worker.terminate();
        reject(new Error(msg.error));
      } else if (msg.result) {
        worker.terminate();
        resolve(msg.result);
      }
    });
    worker.on("error", (e) => {
      worker.terminate();
      reject(e);
    });
    worker.postMessage({ video: videoChunks, audio: audioChunks });
  });
}
