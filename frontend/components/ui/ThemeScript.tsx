import { DEFAULT_THEME, THEME_STORAGE_KEY } from "@/lib/theme";

const themeScript = `(function(){var key=${JSON.stringify(THEME_STORAGE_KEY)};try{var stored=localStorage.getItem(key);if(stored==="dark"||stored==="light"){document.documentElement.dataset.theme=stored;return}}catch(e){}document.documentElement.dataset.theme=${JSON.stringify(DEFAULT_THEME)}})();`;

export function ThemeScript() {
  return <script dangerouslySetInnerHTML={{ __html: themeScript }} />;
}
