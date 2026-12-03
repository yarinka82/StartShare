import {
  Alert, Box, Button, CircularProgress, Paper, Table, TableBody, TableCell, TableContainer,
  TableHead, TablePagination, TableRow, Typography,
} from "@mui/material";
import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

export type Column<T> = {
  key: string;
  label: string;
  align?: "left" | "right";
  nowrap?: boolean;
  render: (row: T) => ReactNode;
};

export type ServerPaging = {
  count: number;
  page: number;      // 0-based
  pageSize: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (size: number) => void;
};

/** Table shell for the staff area: loading / error / empty states, sticky header, pagination. */
export default function StaffTable<T>({ columns, rows, getKey, loading, error, onRetry, toolbar, paging }: {
  columns: Column<T>[];
  rows: T[];
  getKey: (row: T) => string | number;
  loading: boolean;
  error: boolean;
  onRetry: () => void;
  toolbar?: ReactNode;
  paging?: ServerPaging; // если передан, пагинация серверная
}) {
  const { t } = useTranslation();
  const [page, setPage] = useState(0);
  const [perPage, setPerPage] = useState(25);

  const lastPage = Math.max(0, Math.ceil(rows.length / perPage) - 1);
  const current = paging ? paging.page : Math.min(page, lastPage);
  const rowsPerPage = paging ? paging.pageSize : perPage;
  const total = paging ? paging.count : rows.length;
  const visible = paging ? rows : rows.slice(current * perPage, current * perPage + perPage);

  // при серверной пагинации не прячем таблицу на время загрузки: старые строки остаются, только тускнеют
  const showSpinner = loading && (!paging || rows.length === 0);

  return (
    <Paper variant="outlined" sx={{ borderRadius: 3, overflow: "hidden" }}>
      {toolbar && <Box sx={{ p: 2, borderBottom: "1px solid", borderColor: "divider" }}>{toolbar}</Box>}

      {showSpinner ? (
        <Box sx={{ display: "flex", justifyContent: "center", py: 6 }}><CircularProgress /></Box>
      ) : error ? (
        <Alert
          severity="error" sx={{ m: 2 }}
          action={<Button color="inherit" size="small" onClick={onRetry}>{t("common.tryAgain", "Повторити")}</Button>}
        >
          {t("staff.loadError", "Не вдалося завантажити дані.")}
        </Alert>
      ) : rows.length === 0 ? (
        <Typography color="text.secondary" sx={{ py: 6, textAlign: "center" }}>
          {t("staff.empty", "Записів немає.")}
        </Typography>
      ) : (
        <>
          <TableContainer sx={{ maxHeight: "68vh", opacity: loading ? 0.5 : 1, transition: "opacity .15s" }}>
            <Table size="small" stickyHeader>
              <TableHead>
                <TableRow>
                  {columns.map((c) => (
                    <TableCell key={c.key} align={c.align} sx={{ fontWeight: 700, bgcolor: "#f8fafc" }}>
                      {c.label}
                    </TableCell>
                  ))}
                </TableRow>
              </TableHead>
              <TableBody>
                {visible.map((row) => (
                  <TableRow key={getKey(row)} hover>
                    {columns.map((c) => (
                      <TableCell key={c.key} align={c.align} sx={c.nowrap ? { whiteSpace: "nowrap" } : undefined}>
                        {c.render(row)}
                      </TableCell>
                    ))}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
          <TablePagination
            component="div" count={total} page={current} rowsPerPage={rowsPerPage}
            rowsPerPageOptions={[25, 50, 100]}
            onPageChange={(_, p) => (paging ? paging.onPageChange(p) : setPage(p))}
            onRowsPerPageChange={(e) => {
              const n = Number(e.target.value);
              if (paging) paging.onPageSizeChange(n);
              else { setPerPage(n); setPage(0); }
            }}
          />
        </>
      )}
    </Paper>
  );
}