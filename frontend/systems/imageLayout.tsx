import { Dimensions, LayoutChangeEvent } from 'react-native';
import { create } from 'zustand';

export const useImageLayoutStore = create<{ profileWidth: number }>(() => ({
    profileWidth: Dimensions.get('window').width,
}));

export function measureProfile(event: LayoutChangeEvent) {
    const width = event.nativeEvent.layout.width;
    if (width > 0) useImageLayoutStore.setState({ profileWidth: width });
}

export function imageHeightForWidth(width: number, sourceWidth: number, sourceHeight: number) {
    return width * sourceHeight / sourceWidth;
}

export function backgroundFrame(width: number, height: number, sourceWidth: number, sourceHeight: number) {
    const factor = Math.max(height / sourceHeight, width / sourceWidth);
    const imageWidth = sourceWidth * factor;
    const imageHeight = sourceHeight * factor;
    return { width: imageWidth, height: imageHeight, left: (width - imageWidth) / 2,
        top: (height - imageHeight) / 2 };
}
