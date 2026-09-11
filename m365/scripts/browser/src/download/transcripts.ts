// Verbatim port of upstream content.js format converters.
// timeToSeconds / secondsToVTT / convertJSONToVTT / convertJSONToGrouped.

function timeToSeconds(t: string): number {
  const [h, m, s] = t.split(":");
  return (
    Math.round((parseInt(h) * 3600 + parseInt(m) * 60 + parseFloat(s)) * 1000) / 1000
  );
}

function secondsToVTT(seconds: number): string {
  const h = Math.floor(seconds / 3600).toString().padStart(2, "0");
  const m = Math.floor((seconds % 3600) / 60).toString().padStart(2, "0");
  const s = (seconds % 60).toFixed(3).padStart(6, "0");
  return `${h}:${m}:${s}`;
}

export function convertJSONToVTT(transcript: string): string {
  const data = JSON.parse(transcript);
  const entries = data.entries || [];
  let vtt = "WEBVTT\n\n";
  entries.forEach((entry: any, index: number) => {
    const start = secondsToVTT(timeToSeconds(entry.startOffset));
    const end = secondsToVTT(timeToSeconds(entry.endOffset));
    const speaker = entry.speakerDisplayName || "Unknown";
    const text = entry.text || "";
    vtt += `${entry.id || index + 1}\n`;
    vtt += `${start} --> ${end}\n`;
    vtt += `<v ${speaker}>${text}\n\n`;
  });
  return vtt;
}

export function convertJSONToGrouped(jsonText: string): string {
  const data = JSON.parse(jsonText);
  const entries = data.entries || [];
  const grouped: string[] = [];
  let currentSpeaker: string | null = null;
  let bufferText = "";
  entries.forEach((entry: any) => {
    const speaker = entry.speakerDisplayName || "Unknown";
    const text = entry.text || "";
    if (speaker !== currentSpeaker) {
      if (bufferText) {
        grouped.push(`${currentSpeaker}: ${bufferText.trim()}`);
      }
      currentSpeaker = speaker;
      bufferText = text;
    } else {
      bufferText += " " + text;
    }
  });
  // Flush last buffer
  if (bufferText && currentSpeaker) {
    grouped.push(`${currentSpeaker}: ${bufferText.trim()}`);
  }
  return grouped.join("\n\n");
}
