/**
 * Goals over time (UC10/UC13): the last 7 or 30 days of calories, protein and vitamins against
 * their targets, and each vitamin and mineral's average, so repeating gaps become visible.
 * Only foods checked off as eaten count; days with nothing logged are shown faded.
 */
import { useState } from 'react';

import { progressApi } from '../api/endpoints';
import type { History } from '../api/types';
import { formatDate, num, round } from '../utils/format';
import { ErrorMessage, Loading, ProgressBar, useLoad } from './ui';

export function HistoryCard() {
  const [days, setDays] = useState<7 | 30>(7);
  const { data, error, loading } = useLoad(() => progressApi.history(days), [days]);

  return (
    <div className="card" style={{ marginTop: '1rem' }}>
      <div className="row between">
        <h2 style={{ margin: 0 }}>History</h2>
        <div className="tabs" role="tablist" style={{ margin: 0 }}>
          {([7, 30] as const).map((d) => (
            <button
              key={d}
              type="button"
              role="tab"
              aria-selected={days === d}
              className={days === d ? 'active' : ''}
              onClick={() => setDays(d)}
            >
              {d} days
            </button>
          ))}
        </div>
      </div>
      {loading && !data && <Loading />}
      <ErrorMessage error={error} />
      {data && <HistoryBody data={data} />}
    </div>
  );
}

function HistoryBody({ data }: { data: History }) {
  const [open, setOpen] = useState(false);
  if (!data.days.some((d) => d.logged)) {
    return <p className="empty">Nothing checked off in this period yet.</p>;
  }
  const short = data.days.length > 7;
  const label = (date: string) =>
    formatDate(date, short ? { day: 'numeric' } : { weekday: 'short' });
  const average = (key: 'calories_kcal' | 'protein_g') => {
    // Today is not over yet, so it is left out of the averages (still shown in the charts).
    const finished = data.days.slice(0, -1).filter((d) => d.logged);
    if (!finished.length) return 0;
    return finished.reduce((sum, d) => sum + num(d[key]), 0) / finished.length;
  };
  const gaps = data.vitamins.filter((v) => num(v.average_percent) < 50);

  return (
    <div className="stack" style={{ marginTop: '1rem' }}>
      <p className="muted small" style={{ margin: 0 }}>
        {data.logged_days} of the past {data.days.length - 1} days have food checked off. Averages
        use those days only; today is added once it is over.
      </p>
      <div className="grid-3">
        <BarChart
          title="Calories"
          unit="kcal"
          values={data.days.map((d) => (d.logged ? num(d.calories_kcal) : null))}
          labels={data.days.map((d) => label(d.date))}
          target={data.calorie_target}
          summary={`Average ${round(average('calories_kcal'))} kcal${data.calorie_target ? ` · target ${data.calorie_target}` : ''}`}
        />
        <BarChart
          title="Protein"
          unit="g"
          values={data.days.map((d) => (d.logged ? num(d.protein_g) : null))}
          labels={data.days.map((d) => label(d.date))}
          target={data.protein_target}
          summary={`Average ${round(average('protein_g'))} g${data.protein_target ? ` · target ${data.protein_target}` : ''}`}
        />
        <BarChart
          title="Vitamins and minerals"
          unit="%"
          values={data.days.map((d) =>
            d.logged && d.vitamins_percent !== null ? num(d.vitamins_percent) : null,
          )}
          labels={data.days.map((d) => label(d.date))}
          target={100}
          summary="Average % of the 16 daily targets"
        />
      </div>
      {gaps.length > 0 && (
        <p className="status warn small" style={{ margin: 0 }}>
          Often low (below half of the target on average): {gaps.map((v) => v.name).join('; ')}.
        </p>
      )}
      <div>
        <button
          type="button"
          className="ghost small"
          style={{ paddingLeft: 0 }}
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? '▾ Hide' : '▸ Show'} each vitamin and mineral over {data.days.length} days
        </button>
        {open && (
          <ul className="list vitamins">
            {data.vitamins.map((v) => (
              <li key={v.nutrient_usda_id}>
                <span className="vitamin-name">{v.name}</span>
                <span className="vitamin-bar">
                  <ProgressBar value={num(v.average_percent)} max={100} />
                </span>
                <span className="macro vitamin-amount">
                  avg {round(num(v.average_eaten), num(v.target) < 10 ? 1 : 0)} /{' '}
                  {round(num(v.target), 1)} {v.unit} · <b>{round(num(v.average_percent))}%</b>
                  {v.days_below_half > 0 && ` · low ${v.days_below_half}d`}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

/** Simple bar chart: one bar per day, a dashed target line, empty days faded. */
function BarChart({
  title,
  unit,
  values,
  labels,
  target,
  summary,
}: {
  title: string;
  unit: string;
  values: (number | null)[];
  labels: string[];
  target: number | null;
  summary: string;
}) {
  const width = 300;
  const height = 130;
  const top = 10;
  const bottom = 20;
  const max = Math.max(target ?? 0, ...values.map((v) => v ?? 0)) * 1.1 || 1;
  const step = width / values.length;
  const y = (v: number) => top + (height - top - bottom) * (1 - v / max);
  const every = values.length > 10 ? 5 : 1;
  return (
    <div className="card tight">
      <strong className="small">{title}</strong>
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${title}: ${summary}`}>
        {values.map((v, i) => (
          <rect
            key={i}
            x={i * step + step * 0.15}
            width={step * 0.7}
            y={v === null ? height - bottom - 2 : y(v)}
            height={v === null ? 2 : height - bottom - y(v)}
            rx={2}
            fill={v === null ? '#dfe5dc' : '#2f7d5b'}
          >
            <title>
              {labels[i]}: {v === null ? 'nothing logged' : `${round(v)} ${unit}`}
            </title>
          </rect>
        ))}
        {target !== null && (
          <line
            x1={0}
            x2={width}
            y1={y(target)}
            y2={y(target)}
            stroke="#b7791f"
            strokeDasharray="4 3"
            strokeWidth={1.5}
          />
        )}
        {labels.map((text, i) =>
          i % every === 0 ? (
            <text
              key={i}
              x={i * step + step / 2}
              y={height - 6}
              fontSize="10"
              fill="#637268"
              textAnchor="middle"
            >
              {text}
            </text>
          ) : null,
        )}
      </svg>
      <span className="muted small">{summary}</span>
    </div>
  );
}
