import { InputAdornment, MenuItem, TextField, useMediaQuery, useTheme } from "@mui/material";
import { useTranslation } from "react-i18next";
import type { Option } from "../api/types";
import { useProfile, type Name } from "./ProfileProvider";

export type DictKind = "sectors" | "stages" | "businessModels" | "countries";

export function SelectField({ name, items, kind, optional = false }: {
  name: Name; items: Option[]; kind: DictKind; optional?: boolean;
}) {
  const { t } = useTranslation();
  const theme = useTheme();
  const native = useMediaQuery(theme.breakpoints.down("sm"));
  const { values, fieldErrors, readOnly, change } = useProfile();
  const value = items.some((i) => i.code === values[name]) ? values[name] : "";
  const text = (i: Option) => t(`dict.${kind}.${i.code}`, { defaultValue: i.name });
  return (
    <TextField
      data-field={name}
      disabled={readOnly}
      select
      label={t(`profile.fields.${name}`) + (optional ? ` (${t("profile.optional")})` : "")}
      value={value}
      required={!optional}
      onChange={(e) => change(name, e.target.value)}
      error={!!fieldErrors[name]} helperText={fieldErrors[name]}
      slotProps={{ select: { native }, inputLabel: { shrink: native ? true : undefined } }}
    >
      {native ? (
        <>
          {optional ? <option value="">—</option> : <option value="" disabled />}
          {items.map((i) => <option key={i.code} value={i.code}>{text(i)}</option>)}
        </>
      ) : (
        [
          ...(optional ? [<MenuItem key="" value=""><em>—</em></MenuItem>] : []),
          ...items.map((i) => <MenuItem key={i.code} value={i.code}>{text(i)}</MenuItem>),
        ]
      )}
    </TextField>
  );
}

export function NumberField({ name, eur, percent, optional, required }: {
  name: Name; eur?: boolean; percent?: boolean; optional?: boolean; required?: boolean;
}) {
  const { t } = useTranslation();
  const { values, fieldErrors, readOnly, change } = useProfile();
  return (
    <TextField
      data-field={name}
      disabled={readOnly}
      label={t(`profile.fields.${name}`) + (optional ? ` (${t("profile.optional")})` : "")}
      value={values[name]} required={required}
      onChange={(e) => change(name, e.target.value)}
      error={!!fieldErrors[name]} helperText={fieldErrors[name]}
      slotProps={{
        htmlInput: { inputMode: name === "team_size" ? "numeric" : "decimal", autoComplete: "off" },
        input: {
          endAdornment: eur ? <InputAdornment position="end">{t("common.eur")}</InputAdornment>
            : percent ? <InputAdornment position="end">%</InputAdornment> : undefined,
        },
      }}
    />
  );
}