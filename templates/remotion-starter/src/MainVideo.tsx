import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

export interface MainVideoProps {
  headline: string;
  subheadline: string;
  accentColor: string;
}

export const MainVideo: React.FC<MainVideoProps> = ({headline, subheadline, accentColor}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: {damping: 16, stiffness: 140},
  });

  const opacity = interpolate(frame, [0, 15], [0, 1], {extrapolateRight: 'clamp'});
  const translateY = interpolate(enter, [0, 1], [48, 0]);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#0A0A0D',
        justifyContent: 'center',
        alignItems: 'center',
        padding: 72,
        fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, sans-serif',
      }}
    >
      <div
        style={{
          opacity,
          transform: `translateY(${translateY}px)`,
          textAlign: 'center',
          maxWidth: 900,
        }}
      >
        <div
          style={{
            display: 'inline-block',
            padding: '10px 22px',
            borderRadius: 999,
            backgroundColor: `${accentColor}22`,
            border: `1.5px solid ${accentColor}`,
            color: accentColor,
            fontSize: 28,
            fontWeight: 600,
            marginBottom: 32,
          }}
        >
          STUDIO TEMPLATE
        </div>
        <h1
          style={{
            color: '#FFFFFF',
            fontSize: 78,
            fontWeight: 800,
            lineHeight: 1.08,
            margin: 0,
            letterSpacing: -2,
          }}
        >
          {headline}
        </h1>
        <p
          style={{
            color: '#A1A1AA',
            fontSize: 36,
            lineHeight: 1.4,
            marginTop: 28,
          }}
        >
          {subheadline}
        </p>
      </div>
    </AbsoluteFill>
  );
};
