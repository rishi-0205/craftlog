type LogoAssets = {
  dark: string | null;
  light: string | null;
  mark: string | null;
  width: number;
  height: number;
};

export const BRAND: {
  name: string;
  tagline: string;
  logo: LogoAssets;
} = {
  name: "Craftlog",
  tagline: "Bolo, kaam ho jayega",
  logo: {
    dark: null,
    light: null,
    mark: null,
    width: 140,
    height: 40,
  },
};
