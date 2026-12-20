import { colors } from "@/constants/colors";
import { fontSize, scale, space } from "@/constants/sizes";
import { shadowStyle } from "@/constants/typography";
import { Image, StyleSheet, Text, View } from "react-native";

import { IMAGES } from "@/constants/data";
import personas from '@/resources/personas.json';
import { usePersonaStore } from "@/systems/persona";
import { imageHeightForWidth, measureProfile, useImageLayoutStore } from '@/systems/imageLayout';


export default function Profile() {
    const curPersona = usePersonaStore(s => s.curPersona);
    const persona = personas.find(p => p.id === curPersona);
    const width = useImageLayoutStore(s => s.profileWidth);
    const source = IMAGES[curPersona]['PROFILE'];
    const asset = Image.resolveAssetSource(source);
    const height = imageHeightForWidth(width, asset.width, asset.height);

    return (
        <View style={[styles.container, { height }]} onLayout={measureProfile}>
            <Image
                source={source}
                style={[styles.image, { width, height }]}
                resizeMode="contain"
            />
            <View style={styles.textBlock}>
                <View style={styles.titleRow}>
                    <Text style={[styles.name, shadowStyle]}>{persona?.name || ""}</Text>
                    <Text style={[styles.field, shadowStyle]}>{persona?.categoryName || ""}</Text>
                </View>
                <Text style={styles.description}>{persona?.description || ""}</Text>
            </View>
        </View>
    );
}

const styles = StyleSheet.create({
    container: {
        width: "100%",
        flexShrink: 0,
        overflow: 'hidden',
        borderBottomColor: colors.grayLight,
        borderBottomWidth: space.borderWidth,
    },
    textBlock: {
        position: 'absolute',
        top: 0,
        bottom: 0,
        left: space.mainPadding,
        right: '45%',
        flexDirection: "column",
        justifyContent: 'center',
        zIndex: 1,
    },
    titleRow: {
        flexDirection: "row",
        alignItems: "flex-end",
        flexWrap: "wrap",
        marginBottom: space.contentPadding,
    },
    name: {
        color: colors.black,
        fontSize: fontSize.mainTitle,
        fontWeight: "700",
        marginRight: scale(28),
    },
    field: {
        color: colors.black,
        fontSize: scale(40),
        fontWeight: "600",
        marginBottom: scale(16),
    },
    description: {
        color: colors.black,
        fontSize: fontSize.menuBody,
        lineHeight: fontSize.menuBody * 1.5,
    },
    image: {
        position: 'absolute',
        left: 0,
        top: 0,
    },
});
