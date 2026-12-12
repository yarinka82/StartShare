import LanguageIcon from "@mui/icons-material/Language";
import { Button, Menu, MenuItem, ToggleButton, ToggleButtonGroup, useMediaQuery, useTheme } from "@mui/material";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { LANGUAGES } from "../i18n";

/** `onDark` = white text for the blue app bar; set to false on light backgrounds. */
export default function LanguageSwitcher({ onDark = true }: { onDark?: boolean }) {
  const { i18n, t } = useTranslation();
  const theme = useTheme();
  const compact = useMediaQuery(theme.breakpoints.down("sm"));
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const currentCode = i18n.resolvedLanguage ?? "";

  if (compact) {
    return (
      <>
        <Button
          color="inherit" size="small"
          startIcon={<LanguageIcon fontSize="small" />}
          onClick={(e) => setAnchor(e.currentTarget)}
          aria-label={t("nav.language")} aria-haspopup="menu" aria-expanded={!!anchor}
          sx={{ minWidth: 44, minHeight: 40, px: 1, fontWeight: 700, ...(onDark && { bgcolor: "rgba(255,255,255,0.12)" }) }}
        >
          {currentCode.toUpperCase()}
        </Button>
        <Menu anchorEl={anchor} open={!!anchor} onClose={() => setAnchor(null)}>
          {LANGUAGES.map((l) => (
            <MenuItem
              key={l.code} selected={l.code === currentCode} sx={{ minHeight: 44 }}
              onClick={() => { void i18n.changeLanguage(l.code); setAnchor(null); }}
            >
              {l.label}
            </MenuItem>
          ))}
        </Menu>
      </>
    );
  }

  return (
    <ToggleButtonGroup
      size="small"
      exclusive
      value={i18n.resolvedLanguage}
      onChange={(_, code: string | null) => code && i18n.changeLanguage(code)}
      aria-label={t("nav.language")}
      sx={
        onDark
          ? { bgcolor: "rgba(255,255,255,0.12)", "& .MuiToggleButton-root": { color: "inherit", px: 1.2, py: 0.3 } }
          : { "& .MuiToggleButton-root": { px: 1.2, py: 0.3 } }
      }
    >
      {LANGUAGES.map((l) => (
        <ToggleButton key={l.code} value={l.code}>{l.label}</ToggleButton>
      ))}
    </ToggleButtonGroup>
  );
}
