import React from 'react';
import {Composition} from 'remotion';
import {MainVideo} from './MainVideo';

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="MainVideo"
      component={MainVideo}
      durationInFrames={300}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={{
        headline: 'Built with Antigravity Video Studio',
        subheadline: 'Replace with your scene choreography',
        accentColor: '#3B82F6',
      }}
    />
  );
};
