import SearchIcon from "@mui/icons-material/Search";
import { Chip, InputAdornment, MenuItem, Stack, TextField, Typography } from "@mui/material";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import StaffTable, { type Column } from "./StaffTable";
import { useStaffPaged } from "./useStaffPaged";

interface AccessLogEntry {
  id: number;
  accessed_at: string;
  actor_email: string | null;
  actor_type: string;
  action: string;
  target_table: string;
  target_id: number | null;
  subject_user_id: number | null;
  purpose: string;
  subject_count: number;
}

const ACTIONS = ["view", "disclose", "export", "update", "delete"];

function useDebounced<T>(value: T, ms = 400) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setV(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return v;
}

export default function StaffAccessLogPage() {
  const { t, i18n } = useTranslation();

  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(50);
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [action, setAction] = useState("");
  const [actor, setActor] = useState("");
  const [subject, setSubject] = useState("");

  const dActor = useDebounced(actor);
  const dSubject = useDebounced(subject);

  // любой фильтр -> на первую страницу
  useEffect(() => { setPage(0); }, [dateFrom, dateTo, action, dActor, dSubject, pageSize]);

  const { rows, count, loading, error, reload } = useStaffPaged<AccessLogEntry>(
    "/api/auth/staff/access-log/",
    {
      page: page + 1,
      page_size: pageSize,
      date_from: dateFrom,
      date_to: dateTo,
      action,
      actor: dActor,
      subject_user_id: dSubject,
    },
  );

  const columns: Column<AccessLogEntry>[] = [
    {
      key: "time", label: t("staff.dashboard.accessLog.time", "Час"), nowrap: true,
      render: (e) => new Date(e.accessed_at).toLocaleString(i18n.resolvedLanguage),
    },
    {
      key: "actor", label: t("staff.dashboard.accessLog.actor", "Хто"),
      render: (e) => (
        <Stack spacing={0.25}>
          <Typography variant="body2">{e.actor_email ?? "—"}</Typography>
          <Chip label={e.actor_type} size="small" variant="outlined" sx={{ alignSelf: "flex-start" }} />
        </Stack>
      ),
    },
    {
      key: "action", label: t("staff.dashboard.accessLog.action", "Дія"),
      render: (e) => <Chip label={e.action} size="small" color="primary" variant="outlined" />,
    },
    {
      key: "target", label: t("staff.dashboard.accessLog.target", "Обʼєкт"),
      render: (e) => (
        <Typography sx={{ fontFamily: "monospace", fontSize: "0.8rem" }}>
          {e.target_table}{e.target_id ? `#${e.target_id}` : ""}
        </Typography>
      ),
    },
    { key: "subject", label: t("staff.dashboard.accessLog.subject", "Чиї дані"), render: (e) => e.subject_user_id ?? "—" },
    { key: "purpose", label: t("staff.dashboard.accessLog.purpose", "Мета"), render: (e) => e.purpose },
    { key: "count", label: t("staff.dashboard.accessLog.count", "Кількість"), render: (e) => e.subject_count },
  ];

  return (
    <StaffTable
      columns={columns} rows={rows} getKey={(e) => e.id}
      loading={loading} error={error} onRetry={() => void reload()}
      paging={{
        count,
        page,
        pageSize,
        onPageChange: setPage,
        onPageSizeChange: setPageSize,
      }}
      toolbar={
        <Stack direction="row" spacing={1.5} useFlexGap sx={{ flexWrap: "wrap" }}>
          <TextField
            size="small" type="date" label={t("staff.dashboard.accessLog.from", "Від")}
            value={dateFrom} onChange={(e) => setDateFrom(e.target.value)}
            slotProps={{ inputLabel: { shrink: true } }}
          />
          <TextField
            size="small" type="date" label={t("staff.dashboard.accessLog.to", "До")}
            value={dateTo} onChange={(e) => setDateTo(e.target.value)}
            slotProps={{ inputLabel: { shrink: true } }}
          />
          <TextField
            size="small" select label={t("staff.dashboard.accessLog.action", "Дія")}
            value={action} onChange={(e) => setAction(e.target.value)} sx={{ minWidth: 140 }}
          >
            <MenuItem value="">{t("common.all", "Усі")}</MenuItem>
            {ACTIONS.map((a) => <MenuItem key={a} value={a}>{a}</MenuItem>)}
          </TextField>
          <TextField
            size="small" value={actor} onChange={(e) => setActor(e.target.value)}
            placeholder={t("staff.dashboard.accessLog.searchActor", "Email актора")}
            slotProps={{ input: { startAdornment: <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment> } }}
          />
          <TextField
            size="small" value={subject} onChange={(e) => setSubject(e.target.value.replace(/\D/g, ""))}
            placeholder={t("staff.dashboard.accessLog.searchSubject", "ID суб'єкта даних")}
            slotProps={{ input: { startAdornment: <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment> } }}
          />
        </Stack>
      }
    />
  );
}