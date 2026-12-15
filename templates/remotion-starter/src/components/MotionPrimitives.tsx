import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

/** Masked kinetic line-by-line or phrase reveal rising out of an overflow-hidden mask. */
export const KineticMaskText: React.FC<{
  text: string;
  delayFrames?: number;
  style?: React.CSSProperties;
}> = ({text, delayFrames = 0, style}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const progress = spring({
    frame: Math.max(0, frame - delayFrames),
    fps,
    config: {damping: 18, stiffness: 180, mass: 0.8},
  });
  const y = interpolate(progress, [0, 1], [110, 0]);
  const opacity = interpolate(progress, [0, 0.35, 1], [0, 1, 1]);

  return (
    <div style={{overflow: 'hidden', display: 'inline-block'}}>
      <div
        style={{
          transform: `translateY(${y}%)`,
          opacity,
          ...style,
        }}
      >
        {text}
      </div>
    </div>
  );
};

/** Spring-animated UI card container matching modern SaaS motion reels. */
export const MotionCard: React.FC<{
  children: React.ReactNode;
  delayFrames?: number;
  background?: string;
  borderColor?: string;
  style?: React.CSSProperties;
}> = ({
  children,
  delayFrames = 0,
  background = '#14141A',
  borderColor = 'rgba(255,255,255,0.1)',
  style,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const enter = spring({
    frame: Math.max(0, frame - delayFrames),
    fps,
    config: {damping: 16, stiffness: 150},
  });
  const scale = interpolate(enter, [0, 1], [0.92, 1]);
  const translateY = interpolate(enter, [0, 1], [36, 0]);

  return (
    <div
      style={{
        background,
        border: `1.5px solid ${borderColor}`,
        borderRadius: 28,
        padding: 36,
        boxShadow: '0 24px 60px rgba(0,0,0,0.45)',
        transform: `translateY(${translateY}px) scale(${scale})`,
        opacity: interpolate(enter, [0, 0.3, 1], [0, 1, 1]),
        ...style,
      }}
    >
      {children}
    </div>
  );
};

/** Animated pointer cursor with optional click pulse for SaaS UI demos. */
export const AnimatedCursor: React.FC<{
  from: [number, number];
  to: [number, number];
  startFrame: number;
  moveFrames?: number;
  clickFrame?: number;
}> = ({from, to, startFrame, moveFrames = 18, clickFrame}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = spring({
    frame: Math.max(0, frame - startFrame),
    fps,
    durationInFrames: moveFrames,
    config: {damping: 20, stiffness: 140},
  });
  const x = interpolate(t, [0, 1], [from[0], to[0]]);
  const y = interpolate(t, [0, 1], [from[1], to[1]]);

  let scale = 1;
  if (clickFrame !== undefined && frame >= clickFrame && frame <= clickFrame + 10) {
    scale = interpolate(frame, [clickFrame, clickFrame + 4, clickFrame + 10], [1, 0.82, 1]);
  }

  return (
    <svg
      width={44}
      height={44}
      viewBox="0 0 24 24"
      style={{
        position: 'absolute',
        left: x,
        top: y,
        transform: `scale(${scale})`,
        filter: 'drop-shadow(0 6px 14px rgba(0,0,0,0.45))',
        pointerEvents: 'none',
      }}
    >
      <path
        d="M5 3L19 12L12 13.5L9 20L5 3Z"
        fill="#FFFFFF"
        stroke="#0A0A0D"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
    </svg>
  );
};
