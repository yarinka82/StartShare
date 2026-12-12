import { Alert, Button, CircularProgress, Stack, TextField, Typography } from "@mui/material";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link as RouterLink, useLocation } from "react-router-dom";

import { api } from "../api/client";
import { errorText, parseError, type ParsedError } from "../api/errors";
import FormCard from "../components/FormCard";
import { useCooldown } from "../hooks/useCooldown";
import {COARSE_POINTER} from "../utils/device";


const RESEND_COOLDOWN = 60; // seconds

export default function ForgotPasswordPage() {
  const { t } = useTranslation();
  const location = useLocation();
  // the login page passes the e-mail the user has already typed
  const prefill = (location.state as { email?: string } | null)?.email ?? "";
  const { remaining: cooldown, start: startCooldown } = useCooldown(RESEND_COOLDOWN);

  const [email, setEmail] = useState(prefill);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [err, setErr] = useState<ParsedError | null>(null);

  async function send() {
    if (busy) return;
    setBusy(true);
    setErr(null);
    try {
      await api.forgotPassword(email.trim());
      setDone(true);
      startCooldown();
    } catch (ex) {
      setErr(parseError(ex));
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    void send();
  }

  return (
    <FormCard title={t("forgot.title")}>
      {done ? (
        <>
          <Alert severity="success">{t("forgot.done")}</Alert>
          <Typography variant="body2" color="text.secondary">
            {t("forgot.doneHint", {
              email: email.trim(),
              defaultValue: "Адреса: {{email}}. Лист може йти кілька хвилин, перевірте також папку «Спам».",
            })}
          </Typography>
          {err?.detail && <Alert severity="error">{errorText(t, err.detail)}</Alert>}
          <Stack direction={{ xs: "column", sm: "row" }} useFlexGap spacing={1}>
            <Button fullWidth variant="outlined" onClick={() => void send()} disabled={busy || cooldown > 0}>
              {cooldown > 0
                ? `${t("forgot.resend", "Надіслати ще раз")} (${cooldown})`
                : t("forgot.resend", "Надіслати ще раз")}
            </Button>
            <Button fullWidth color="inherit" onClick={() => { setDone(false); setErr(null); }}>
              {t("forgot.changeEmail", "Змінити e-mail")}
            </Button>
          </Stack>
        </>
      ) : (
        <form onSubmit={submit} noValidate>
          <Stack spacing={{ xs: 2, sm: 2.5 }}>
            <Typography color="text.secondary">{t("forgot.text")}</Typography>
            {err?.detail && <Alert severity="error">{errorText(t, err.detail)}</Alert>}
            <TextField
              label={t("common.email")} name="email" type="email" autoComplete="username" required
              autoFocus={!prefill && !COARSE_POINTER}
              value={email}
              onChange={(e) => { setEmail(e.target.value); if (err) setErr(null); }}
              slotProps={{
                htmlInput: {
                  inputMode: "email", enterKeyHint: "send",
                  autoCapitalize: "none", autoCorrect: "off", spellCheck: false,
                },
              }}
            />
            <Button
              type="submit" variant="contained" size="large" disabled={busy || !email.trim()}
              startIcon={busy ? <CircularProgress size={18} color="inherit" /> : undefined}
            >
              {t("forgot.submit")}
            </Button>
          </Stack>
        </form>
      )}
      <Button component={RouterLink} to="/login">
        {t("common.backToLogin")}
      </Button>
    </FormCard>
  );
}