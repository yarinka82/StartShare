import DynamicFeedOutlinedIcon from "@mui/icons-material/DynamicFeedOutlined";
import {
  Alert, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem,
  Skeleton, Snackbar, Stack, TextField, Typography,
} from "@mui/material";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useFeedSummary } from "./FeedContext";
import {Link as RouterLink, Navigate, useSearchParams} from "react-router-dom";
import { api } from "../api/client";
import type { FeedCardDto, FeedFilters, FeedRespondInput, Option } from "../api/types";
import BlindTeaserCard from "../components/BlindTeaserCard";
import EmptyState from "../components/EmptyState";
import { FOOTER_HEIGHT } from "../components/footerConfig";
import MandateHistoryModal from "../components/MandateHistoryModal";
import { useInvestor } from "./InvestorProvider";

type Toast = { severity: "success" | "error"; message: string } | null;

const emptyFilters: FeedFilters = { sector: [], stage: [], country: [], onlyNew: false, onlyDigest: false };

function useFeedList(filters: FeedFilters) {
  const key = JSON.stringify(filters);
  const [items, setItems] = useState<FeedCardDto[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [hasMandate, setHasMandate] = useState(true);
  const [digestEnabled, setDigestEnabled] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState(false);
  const [params, setParams] = useSearchParams();
  const seq = useRef(0);   // отбрасывает ответы устаревших запросов при быстрой смене фильтров

  const reload = useCallback(async () => {
    const run = ++seq.current;
    setLoading(true);
    setError(false);
    try {
      const r = await api.getFeed(JSON.parse(key) as FeedFilters);
      if (run !== seq.current) return;
      setItems(r.items);
      setNextCursor(r.next_cursor);
      setHasMandate(r.has_mandate);
      setDigestEnabled(r.digest_enabled);
    } catch {
      if (run === seq.current) setError(true);
    } finally {
      if (run === seq.current) setLoading(false);
    }
  }, [key]);

  useEffect(() => { void reload(); }, [reload]);
  useEffect(() => {
    const id = params.get("digest");
    if (!id) return;
    api.markDigestOpened(id).catch(() => {}).finally(() => {
      params.delete("digest");
      setParams(params, { replace: true });
    });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const loadMore = useCallback(async () => {
    if (!nextCursor || loadingMore) return;
    const run = seq.current;
    setLoadingMore(true);
    try {
      const r = await api.getFeed(JSON.parse(key) as FeedFilters, nextCursor);
      if (run !== seq.current) return;
      setItems((prev) => {
        const seen = new Set(prev.map((c) => c.id));
        return [...prev, ...r.items.filter((c) => !seen.has(c.id))];
      });
      setNextCursor(r.next_cursor);
    } catch {
      /* кнопку можно нажать ещё раз */
    } finally {
      setLoadingMore(false);
    }
  }, [key, nextCursor, loadingMore]);

  const removeCard = useCallback((id: string) => setItems((prev) => prev.filter((c) => c.id !== id)), []);

  return { items, nextCursor, hasMandate, digestEnabled, loading, loadingMore, error, reload, loadMore, removeCard };
}

export default function FeedPage() {
  const { t } = useTranslation();
  const { state, dicts, profile } = useInvestor();
  const mandate = state.mandate;

  const [filters, setFilters] = useState<FeedFilters>(emptyFilters);
  const { items, nextCursor, hasMandate, digestEnabled, loading, loadingMore, error, reload, loadMore, removeCard } =
    useFeedList(filters);

  const [historyOpen, setHistoryOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<Toast>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [interestedModalOpen, setInterestedModalOpen] = useState(false);
  const [investorMessage, setInvestorMessage] = useState("");
  const [declineModalOpen, setDeclineModalOpen] = useState(false);
  const [declineReason, setDeclineReason] = useState("");
  const { refreshSummary } = useFeedSummary();
  // фильтры только сужают мандат: показываем значения из мандата (пустые стадии = все)
  const narrow = (all: Option[], codes?: string[]) =>
    codes && codes.length ? all.filter((o) => codes.includes(o.code)) : all;
  const filterOptions = useMemo(() => ({
    sector: narrow(dicts.sectors, mandate?.sector_codes),
    stage: narrow(dicts.stages, mandate?.stage_codes),
    country: narrow(dicts.countries, mandate?.country_codes),
  }), [dicts, mandate]);

  const optLabel = (kind: "sectors" | "stages" | "countries") => (o: Option) =>
    t(`dict.${kind}.${o.code}`, { defaultValue: o.name });

  const hasFilters =
    filters.sector.length > 0 || filters.stage.length > 0 || filters.country.length > 0 ||
    filters.onlyNew || (digestEnabled && filters.onlyDigest);

  const renderFilter = (
    name: "sector" | "stage" | "country", kind: "sectors" | "stages" | "countries", label: string,
  ) => (
    <TextField
      select size="small" fullWidth label={label}
      value={filters[name]}
      onChange={(e) => {
        const v = e.target.value as unknown;
        setFilters((f) => ({ ...f, [name]: typeof v === "string" ? v.split(",") : (v as string[]) }));
      }}
      slotProps={{
        select: {
          multiple: true,
          renderValue: (v) =>
            (v as string[])
              .map((c) => { const o = filterOptions[name].find((x) => x.code === c); return o ? optLabel(kind)(o) : c; })
              .join(", "),
        },
      }}
    >
      {filterOptions[name].map((o) => (
        <MenuItem key={o.code} value={o.code}>{optLabel(kind)(o)}</MenuItem>
      ))}
    </TextField>
  );

  const toggleChip = (key: "onlyNew" | "onlyDigest", text: string) => (
    <Chip
      label={text} onClick={() => setFilters((f) => ({ ...f, [key]: !f[key] }))}
      aria-pressed={filters[key]}
      color={filters[key] ? "primary" : "default"} variant={filters[key] ? "filled" : "outlined"}
    />
  );

  const failToast = (e: unknown) =>
    setToast({
      severity: "error",
      message: (e as Error)?.message || t("matching.respondError", "Не вдалося надіслати відповідь. Спробуйте ще раз."),
    });

  async function respond(body: FeedRespondInput, success: string, close: () => void) {
    if (!activeId || busy) return;
    setBusy(true);
    try {
      await api.respondToFeedCard(activeId, body);
      removeCard(activeId);
      void refreshSummary();
      close();
      setActiveId(null);
      setToast({ severity: "success", message: success });
    } catch (e) {
      const st = (e as { status?: number })?.status;
      if (st === 409 || st === 404) {
        removeCard(activeId);
        void refreshSummary();
        close();
        setActiveId(null);
        setToast({ severity: "error", message: t("matching.cardStale", "Картка вже неактуальна. Список оновлено.") });
      } else {
        failToast(e);
      }
    } finally {
      setBusy(false);
    }
  }

  const handleInterestedClick = (id: string) => {
    setActiveId(id);
    setInvestorMessage("");
    setInterestedModalOpen(true);
  };
  const handleDeclineClick = (id: string) => {
    setActiveId(id);
    setDeclineReason("");
    setDeclineModalOpen(true);
  };

  if (!profile) return <Navigate to="/investor/profile" replace />;

  return (
    <Stack spacing={3}>
      <Box sx={{ display: "flex", flexDirection: "column", alignItems: "flex-start", gap: 0.5 }}>
        <Typography variant="h4" component="h1" sx={{ fontWeight: 800, color: "#0b2142" }}>
          {t("investor.cabinetTitle", "Кабінет інвестора")}
        </Typography>
          <Typography variant="body2" color="text.secondary">
            {digestEnabled
              ? t("investor.feedSubtitle", "Усі стартапи, що підходять під ваш мандат. Найкращі збіги тижня приходять у дайджесті щопонеділка.")
              : t("investor.feedSubtitleNoDigest", "Усі стартапи, що підходять під ваш мандат.")}
          </Typography>
      </Box>

      {hasMandate && (
        <Stack spacing={1.5} sx={{ maxWidth: 720 }}>
          <Box
            sx={{
              display: "grid", gap: 2,
              gridTemplateColumns: { xs: "1fr", sm: "repeat(3, minmax(0, 1fr))" },
            }}
          >
            {renderFilter("sector", "sectors", t("investor.mandate.sectors", "Сектори"))}
            {renderFilter("stage", "stages", t("investor.mandate.stages", "Стадії"))}
            {renderFilter("country", "countries", t("investor.mandate.countries", "Країни"))}
          </Box>

            <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap", alignItems: "center" }}>
              {toggleChip("onlyNew", t("investor.feed.new", "Нові"))}
              {digestEnabled && toggleChip("onlyDigest", t("investor.feed.inDigest", "У дайджесті цього тижня"))}
              {hasFilters && (
                <Button size="small" onClick={() => setFilters(emptyFilters)} sx={{ textTransform: "none" }}>
                  {t("investor.feed.resetFilters", "Скинути фільтри")}
                </Button>
              )}
            </Stack>
        </Stack>
      )}

      <Box sx={{ maxWidth: 720 }}>
        {loading ? (
          <Stack spacing={3}>
            {[0, 1].map((i) => <Skeleton key={i} variant="rounded" height={240} sx={{ borderRadius: 3 }} />)}
          </Stack>
        ) : error ? (
          <Alert
            severity="error"
            action={<Button color="inherit" size="small" onClick={() => void reload()}>{t("common.tryAgain", "Повторити")}</Button>}
          >
            {t("investor.feedLoadError", "Не вдалося завантажити стрічку.")}
          </Alert>
        ) : !hasMandate ? (
          <Alert
            severity="info"
            action={<Button color="inherit" size="small" component={RouterLink} to="/investor">{t("investor.editMandateBtn", "Налаштувати мандат")}</Button>}
          >
            {t("investor.feed.noMandate", "Спочатку збережіть мандат: за ним ми підбираємо стартапи.")}
          </Alert>
        ) : items.length === 0 && !nextCursor ? (
          <Stack spacing={2} sx={{ alignItems: "flex-start" }}>
            <EmptyState
              icon={<DynamicFeedOutlinedIcon />}
              title={hasFilters
                ? t("investor.feed.emptyFilteredTitle", "За цими фільтрами нічого не знайдено")
                : t("investor.emptyFeedTitle", "Нових тизерів поки немає")}
              text={hasFilters
                ? t("investor.feed.emptyFilteredText", "Спробуйте зняти частину фільтрів.")
                : digestEnabled
                  ? t("investor.feed.emptyText", "Поки що немає стартапів, що підходять під ваш мандат. Нові з'являються одразу після публікації, а найкращі збіги тижня приходять у дайджесті щопонеділка.")
                  : t("investor.feed.emptyTextNoDigest", "Поки що немає стартапів, що підходять під ваш мандат. Нові з'являються одразу після публікації.")}
            />
            {hasFilters && (
              <Button onClick={() => setFilters(emptyFilters)} sx={{ textTransform: "none" }}>
                {t("investor.feed.resetFilters", "Скинути фільтри")}
              </Button>
            )}
          </Stack>
        ) : (
          <Stack spacing={3}>
            {items.map((card) => {
              const showDigest = digestEnabled && card.in_digest;
              return (
                <Box key={card.id}>
                  {(showDigest || card.is_new) && (
                    <Stack direction="row" spacing={1} sx={{ mb: 1 }}>
                      {showDigest && (
                        <Chip size="small" color="primary" variant="outlined"
                          label={t("investor.feed.inDigest", "У дайджесті цього тижня")} />
                      )}
                      {card.is_new && <Chip size="small" color="success" label={t("investor.feed.new", "Нове")} />}
                    </Stack>
                  )}
                <BlindTeaserCard
                  id={card.id}
                  sector={card.sector}
                  stage={card.stage}
                  country={card.country}
                  targetAmountEur={card.target_amount}
                  mrrEur={card.mrr}
                  teamSize={card.team_size}
                  headline={card.headline}
                  problemSolution={card.problem_solution}
                  teamSummary={card.team_summary}
                  matchReasons={card.match_reasons ?? []}
                  onInterested={handleInterestedClick}
                  onDecline={handleDeclineClick}
                />
              </Box>
              );
            })}
            {nextCursor && (
              <Button variant="outlined" onClick={() => void loadMore()} disabled={loadingMore}
                sx={{ textTransform: "none", alignSelf: "center" }}>
                {t("investor.feed.showMore", "Показати ще")}
              </Button>
            )}
          </Stack>
        )}
      </Box>

      {/* Діалог «Цікаво» */}
      <Dialog open={interestedModalOpen} onClose={() => !busy && setInterestedModalOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle sx={{ fontWeight: 700, color: "#0b2142" }}>
          {t("matching.interestedModalTitle", "Виявити інтерес до стартапу")}
        </DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            {t("matching.interestedModalHint",
              "Стартап отримає запит з назвою вашого фонду. Ви можете додати коротке персональне повідомлення (опціонально):")}
          </Typography>
          <TextField
            fullWidth multiline rows={3}
            placeholder={t("matching.messagePlaceholder", "Наприклад: Цікавий проєкт, хотіли б поспілкуватися щодо бізнес-моделі...")}
            value={investorMessage}
            onChange={(e) => setInvestorMessage(e.target.value.slice(0, 500))}
            helperText={`${investorMessage.length}/500`}
          />
        </DialogContent>
        <DialogActions sx={{ p: 2.5 }}>
          <Button onClick={() => setInterestedModalOpen(false)} color="inherit" disabled={busy}>
            {t("common.cancel", "Скасувати")}
          </Button>
          <Button
            variant="contained" disabled={busy}
            onClick={() => void respond(
              { action: "interested", investor_message: investorMessage.trim() || undefined },
              t("matching.interestSent", "Запит надіслано стартапу."),
              () => setInterestedModalOpen(false),
            )}
          >
            {t("matching.sendInterestBtn", "Надіслати запит на інтро")}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Діалог «Ні» */}
      <Dialog open={declineModalOpen} onClose={() => !busy && setDeclineModalOpen(false)} maxWidth="xs" fullWidth>
        <DialogTitle sx={{ fontWeight: 700, color: "#0b2142" }}>
          {t("matching.declineTitle", "Чому цей проєкт не підійшов?")}
        </DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            {t("matching.declineHint", "Цей зворотний зв'язок допоможе оптимізувати наступні підбірки.")}
          </Typography>
          <TextField
            select fullWidth size="small"
            label={t("matching.reasonLabel", "Reason (optional)")}
            value={declineReason}
            onChange={(e) => setDeclineReason(e.target.value)}
            slotProps={{ select: { displayEmpty: true }, inputLabel: { shrink: true } }}
          >
            <MenuItem value=""><em>{t("matching.pleaseChoose", "Bitte wählen")}</em></MenuItem>
            {(dicts.decline_reasons ?? []).map((r) => (
              <MenuItem key={r.code} value={r.code}>{r.name}</MenuItem>
            ))}
          </TextField>
        </DialogContent>
        <DialogActions sx={{ p: 2 }}>
          <Button onClick={() => setDeclineModalOpen(false)} color="inherit" disabled={busy}>
            {t("common.cancel", "Скасувати")}
          </Button>
          <Button
            variant="contained" color="error" disabled={busy}
            onClick={() => void respond(
              { action: "declined", decline_reason: declineReason || undefined },
              t("matching.declineSent", "Проєкт відхилено."),
              () => setDeclineModalOpen(false),
            )}
          >
            {t("matching.declineBtn", "Відхилити проєкт")}
          </Button>
        </DialogActions>
      </Dialog>

      <MandateHistoryModal open={historyOpen} onClose={() => setHistoryOpen(false)} />

      <Snackbar
        open={!!toast} autoHideDuration={3500} onClose={() => setToast(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "right" }}
        sx={{ bottom: { xs: FOOTER_HEIGHT + 8, sm: FOOTER_HEIGHT + 24 } }}
      >
        <Alert severity={toast?.severity ?? "success"} variant="filled" onClose={() => setToast(null)}>
          {toast?.message}
        </Alert>
      </Snackbar>
    </Stack>
  );
}