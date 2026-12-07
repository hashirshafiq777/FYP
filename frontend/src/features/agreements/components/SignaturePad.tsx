import { useCallback, useRef, useState, type PointerEvent } from "react";

import Button from "../../../components/Button";
import { CheckCircleIcon } from "../../../components/icons";
import { useI18n } from "../../../i18n/useI18n";
import type { StoredSignature } from "../api";

interface SignaturePadProps {
  /** "Seller", "Witness of the Seller" … */
  label: string;
  /** The name the agreement gives this signer; pre-fills the name box. */
  defaultName: string;
  signature: StoredSignature | null;
  disabled?: boolean;
  busy?: boolean;
  onSign: (name: string, image: string) => void;
  onRemove: () => void;
}

const WIDTH = 360;
const HEIGHT = 120;

/**
 * Sign on the screen: draw with a mouse, finger or pen, and type the name (R13.1).
 *
 * The drawing is sent as a small PNG. Once stored, the pad shows the stored
 * signature with the time it was made, and offers to remove it.
 */
export default function SignaturePad({
  label,
  defaultName,
  signature,
  disabled,
  busy,
  onSign,
  onRemove,
}: SignaturePadProps) {
  const { t, formatDate } = useI18n();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const drawing = useRef(false);
  const [hasInk, setHasInk] = useState(false);
  const [name, setName] = useState(defaultName);

  // Follow the agreement's own name for this signer until the user types one.
  const [lastDefault, setLastDefault] = useState(defaultName);
  if (defaultName !== lastDefault) {
    setLastDefault(defaultName);
    if (name === lastDefault) setName(defaultName);
  }

  const context = useCallback(() => {
    const ctx = canvasRef.current?.getContext("2d") ?? null;
    if (ctx) {
      ctx.lineWidth = 2.2;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.strokeStyle = "#0f2236";
    }
    return ctx;
  }, []);

  const point = (event: PointerEvent<HTMLCanvasElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    return {
      x: ((event.clientX - rect.left) / (rect.width || 1)) * WIDTH,
      y: ((event.clientY - rect.top) / (rect.height || 1)) * HEIGHT,
    };
  };

  const start = (event: PointerEvent<HTMLCanvasElement>) => {
    if (disabled) return;
    const ctx = context();
    if (!ctx) return;
    drawing.current = true;
    event.currentTarget.setPointerCapture?.(event.pointerId);
    const { x, y } = point(event);
    ctx.beginPath();
    ctx.moveTo(x, y);
  };

  const move = (event: PointerEvent<HTMLCanvasElement>) => {
    if (!drawing.current) return;
    const ctx = context();
    if (!ctx) return;
    const { x, y } = point(event);
    ctx.lineTo(x, y);
    ctx.stroke();
    setHasInk(true);
  };

  const stop = () => {
    drawing.current = false;
  };

  const clear = useCallback(() => {
    canvasRef.current?.getContext("2d")?.clearRect(0, 0, WIDTH, HEIGHT);
    setHasInk(false);
  }, []);

  if (signature) {
    return (
      <div className="signature signature--signed">
        <p className="signature__label">{label}</p>
        <img className="signature__image" src={signature.image} alt={t("agreements.sign.imageAlt", { name: signature.name })} />
        <p className="signature__meta">
          <CheckCircleIcon size={14} />
          <span>
            {signature.name} · {formatDate(signature.signed_at)}
          </span>
        </p>
        <Button size="sm" variant="ghost" disabled={disabled || busy} onClick={onRemove}>
          {t("agreements.sign.remove")}
        </Button>
      </div>
    );
  }

  const ready = hasInk && name.trim().length > 0;
  const nameId = `signature-name-${label.replace(/\s+/g, "-").toLowerCase()}`;

  return (
    <div className="signature">
      <p className="signature__label">{label}</p>
      <canvas
        ref={canvasRef}
        className="signature__canvas"
        width={WIDTH}
        height={HEIGHT}
        role="img"
        aria-label={t("agreements.sign.canvas", { label })}
        onPointerDown={start}
        onPointerMove={move}
        onPointerUp={stop}
        onPointerLeave={stop}
      />
      <label className="visually-hidden" htmlFor={nameId}>
        {t("agreements.sign.name", { label })}
      </label>
      <input
        id={nameId}
        className="signature__name"
        value={name}
        placeholder={t("agreements.sign.name", { label })}
        maxLength={120}
        dir="auto"
        disabled={disabled}
        onChange={(event) => setName(event.target.value)}
      />
      <div className="signature__actions">
        <Button
          size="sm"
          loading={busy}
          disabled={disabled || !ready}
          onClick={() => {
            const image = canvasRef.current?.toDataURL("image/png");
            if (image) onSign(name.trim(), image);
            // If this signature is later removed, the pad comes back as a blank canvas.
            setHasInk(false);
          }}
        >
          {t("agreements.sign.sign")}
        </Button>
        <Button size="sm" variant="ghost" disabled={disabled || !hasInk} onClick={clear}>
          {t("agreements.sign.clear")}
        </Button>
      </div>
    </div>
  );
}
