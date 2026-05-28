import type { ColorSchemeName } from 'react-native';

export type MonitoringTone = 'success' | 'warning' | 'danger' | 'info' | 'neutral';

export type MonitoringPalette = {
  pageBackground: string;
  cardBackground: string;
  cardAltBackground: string;
  border: string;
  shadow: string;
  heroStart: string;
  heroEnd: string;
  heroText: string;
  title: string;
  text: string;
  textMuted: string;
  tabBackground: string;
  tabBorder: string;
  tabInactive: string;
  tone: Record<
    MonitoringTone,
    {
      background: string;
      text: string;
      border: string;
    }
  >;
};

const lightPalette: MonitoringPalette = {
  pageBackground: '#F2F7F9',
  cardBackground: '#FFFFFF',
  cardAltBackground: '#EAF3F8',
  border: '#CFE0E8',
  shadow: '#11334726',
  heroStart: '#0D3B58',
  heroEnd: '#187F8F',
  heroText: '#F5FCFF',
  title: '#10222E',
  text: '#233742',
  textMuted: '#5C707C',
  tabBackground: '#FFFFFF',
  tabBorder: '#CFE0E8',
  tabInactive: '#7C8C96',
  tone: {
    success: { background: '#E0F2E8', text: '#1A5E3A', border: '#A8D8BC' },
    warning: { background: '#FFF1DD', text: '#9A4C00', border: '#F3C58A' },
    danger: { background: '#FFE7E5', text: '#9B231B', border: '#F1AAA3' },
    info: { background: '#E4F1FF', text: '#0F4F8C', border: '#B2D2F6' },
    neutral: { background: '#EDF1F5', text: '#43535E', border: '#CFD8DE' },
  },
};

const darkPalette: MonitoringPalette = {
  pageBackground: '#0E171D',
  cardBackground: '#16242E',
  cardAltBackground: '#1B2E3A',
  border: '#29404E',
  shadow: '#00000066',
  heroStart: '#11374F',
  heroEnd: '#1D6573',
  heroText: '#EAF8FF',
  title: '#E8F2F6',
  text: '#D3E2EA',
  textMuted: '#9FB2BC',
  tabBackground: '#132029',
  tabBorder: '#29404E',
  tabInactive: '#95A7B1',
  tone: {
    success: { background: '#1F3A2A', text: '#97D5AF', border: '#2F5D43' },
    warning: { background: '#3A2C19', text: '#F7C180', border: '#5E4729' },
    danger: { background: '#3D2222', text: '#F3A6A0', border: '#684040' },
    info: { background: '#1C3448', text: '#9BC8F0', border: '#315A7A' },
    neutral: { background: '#263540', text: '#BDD0DD', border: '#3C5362' },
  },
};

export function getMonitoringPalette(colorScheme: ColorSchemeName): MonitoringPalette {
  return colorScheme === 'dark' ? darkPalette : lightPalette;
}
