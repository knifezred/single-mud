import type { Theme } from "@unocss/preset-uno";
import presetUno from "@unocss/preset-uno";
import { presetIcons } from "@unocss/preset-icons";
import transformerDirectives from "@unocss/transformer-directives";
import transformerVariantGroup from "@unocss/transformer-variant-group";
import { defineConfig } from "@unocss/vite";

export default defineConfig<Theme>({
  content: {
    pipeline: {
      exclude: ["node_modules", "dist"],
    },
  },
  presets: [
    presetUno(),
    presetIcons({
      prefix: "i-", // 前缀，如 i-home
      extraProperties: { display: "inline-block" }, // 确保图标正确显示
    }),
  ],
  theme: {
    colors: {
      // 主色调 - 暗红/赤铜色（仙侠风格主色）
      primary: {
        DEFAULT: "#8a2b2b",
        light: "#b33a3a",
        dark: "#661b1b",
      },
      // 辅助色 - 金色/琥珀色（古风点缀）
      secondary: {
        DEFAULT: "#d4a76a",
        light: "#e6c08e",
        dark: "#b38854",
      },
      // 功能性颜色（古风风格化）
      success: "#5b8c5a",
      warning: "#c49000",
      error: "#941b0c",
      info: "#4a6fa5",

      // 中性色 - 墨黑/深灰（江湖氛围）
      surface: {
        100: "#332e2e",
        200: "#2a2727",
        300: "#242020",
        400: "#1d1a1a",
        500: "#191616",
        600: "#141212",
        700: "#100e0e",
        800: "#0c0b0b",
        900: "#080707",
        950: "#050404",
      },

      // 文本颜色（古风质感）
      text: {
        primary: "#d3c6a6",
        secondary: "#a99f8a",
        disabled: "#6b6555",
      },

      // 背景色（仙侠暗色基调）
      dark: "#090807",
      bg: "#12100d",

      // 特殊色 - 紫色/青色（仙侠神秘感）
      mystic: {
        purple: "#8a5a8a",
        cyan: "#4a8a8a",
        blue: "#4a5a8a",
      },
    },
    fontSize: {
      "icon-xs": "0.875rem",
      "icon-small": "1rem",
      icon: "1.125rem",
      "icon-large": "1.5rem",
      "icon-xl": "2rem",
    },
    boxShadow: {
      // 现代化阴影
      sm: "0 1px 2px 0 rgb(0 0 0 / 0.05)",
      DEFAULT: "0 1px 3px 0 rgb(0 0 0 / 0.1), 0 1px 2px -1px rgb(0 0 0 / 0.1)",
      md: "0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1)",
      lg: "0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)",
      hover:
        "0 20px 25px -5px rgb(0 0 0 / 0.1), 0 8px 10px -6px rgb(0 0 0 / 0.1)",
    },
    borderRadius: {
      // 圆角定义
      sm: "0.25rem",
      DEFAULT: "0.375rem",
      md: "0.5rem",
      lg: "0.75rem",
      xl: "1rem",
      full: "9999px",
    },
  },
  shortcuts: {
    // 卡片样式 - 古风卷轴效果
    "card-wrapper":
      "rounded-md bg-surface-900 border border-secondary/30 shadow-md",

    // 按钮样式 - 主按钮（赤铜色调）
    "btn-primary":
      "px-4 py-2 bg-primary text-text-primary border border-primary-dark/50 rounded-md font-medium transition-all duration-200 hover:bg-primary-light active:bg-primary-dark shadow-sm focus:outline-none disabled:opacity-50 disabled:cursor-not-allowed",

    // 按钮样式 - 次要按钮（古朴质感）
    "btn-secondary":
      "px-3 py-2 bg-surface-800 text-text-primary border border-surface-600 rounded-md font-medium transition-all duration-200 hover:bg-surface-700 active:bg-surface-600 shadow-sm focus:outline-none disabled:opacity-50 disabled:cursor-not-allowed",

    // 按钮样式 - 图标按钮
    "btn-icon":
      "w-10 h-10 flex items-center justify-center rounded-full bg-surface-800 text-text-primary border border-surface-600 transition-all duration-200 hover:bg-secondary/20 active:bg-secondary/30 shadow-sm focus:outline-none disabled:opacity-50 disabled:cursor-not-allowed",

    // 功能按钮样式（古风质感）
    "btn-function":
      "flex flex-col items-center justify-center py-2 px-1 rounded-md bg-surface-800 text-text-primary border border-surface-600 transition-all duration-200 hover:bg-secondary/20 active:bg-secondary/30 shadow-sm active:scale-95 focus:outline-none",
  },
  transformers: [transformerDirectives(), transformerVariantGroup()],
});
