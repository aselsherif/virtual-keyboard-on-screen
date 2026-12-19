// Draws the commands from src/streamlit/draw_recorder.py on a 2D canvas.
//
// Coordinates are frame pixels in the mirrored frame, colors are CSS hex.
// A thickness below 0 means cv2.FILLED.

// Hershey Simplex cap height relative to a font's size
const CAP_HEIGHT = 0.72;
const ASCII = /^[\x00-\x7F]*$/;

export function drawVideoMirrored(ctx, video, width, height) {
  ctx.save();
  ctx.translate(width, 0);
  ctx.scale(-1, 1);
  ctx.drawImage(video, 0, 0, width, height);
  ctx.restore();
}

export function drawOps(ctx, ops) {
  const { width, height } = ctx.canvas;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  for (const op of ops) {
    switch (op[0]) {
      case "rect": {
        const [, x1, y1, x2, y2, color, thickness] = op;
        const left = Math.min(x1, x2);
        const top = Math.min(y1, y2);
        const w = Math.abs(x2 - x1);
        const h = Math.abs(y2 - y1);
        if (thickness < 0) {
          ctx.fillStyle = color;
          ctx.fillRect(left, top, w + 1, h + 1);
        } else {
          ctx.strokeStyle = color;
          ctx.lineWidth = thickness;
          ctx.strokeRect(left, top, w, h);
        }
        break;
      }
      case "line": {
        const [, x1, y1, x2, y2, color, thickness] = op;
        ctx.strokeStyle = color;
        ctx.lineWidth = Math.max(1, thickness);
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.stroke();
        break;
      }
      case "circle": {
        const [, x, y, radius, color, thickness] = op;
        ctx.beginPath();
        ctx.arc(x, y, radius, 0, Math.PI * 2);
        if (thickness < 0) {
          ctx.fillStyle = color;
          ctx.fill();
        } else {
          ctx.strokeStyle = color;
          ctx.lineWidth = thickness;
          ctx.stroke();
        }
        break;
      }
      case "text": {
        // cv2 measured the text's width and height; size and stretch the
        // browser font to fit the same box, so the layout matches
        const [, text, x, y, w, h, color, thickness] = op;
        const size = Math.max(6, h / CAP_HEIGHT);
        ctx.font = `${thickness >= 2 ? 600 : 400} ${size}px system-ui, sans-serif`;
        ctx.fillStyle = color;
        ctx.textBaseline = "alphabetic";
        const measured = ctx.measureText(text).width;
        let stretch = 1;
        if (measured > 0 && w > 0) {
          // Non-ASCII text (Arabic) only shrinks: cv2 drew it as "?"s
          stretch = ASCII.test(text) ? w / measured : Math.min(1, w / measured);
        }
        ctx.save();
        ctx.translate(x, y);
        ctx.scale(stretch, 1);
        ctx.fillText(text, 0, 0);
        ctx.restore();
        break;
      }
      case "blend": {
        const [, x1, y1, x2, y2, color, opacity] = op;
        ctx.globalAlpha = opacity;
        ctx.fillStyle = color;
        ctx.fillRect(x1, y1, x2 - x1, y2 - y1);
        ctx.globalAlpha = 1;
        break;
      }
      case "dim": {
        const [, factor] = op;
        ctx.fillStyle = `rgba(0, 0, 0, ${1 - factor})`;
        ctx.fillRect(0, 0, width, height);
        break;
      }
      default:
        console.warn("Unknown draw command", op);
    }
  }
}
