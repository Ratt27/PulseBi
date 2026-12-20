const ACRONYMS = new Set([
  'id', 'nps', 'roas', 'roi', 'mrr', 'arr', 'aov', 'clv', 'ltv', 'gmv',
  'hr', 'it', 'ai', 'sku', 'url', 'api', 'usa', 'uk', 'eu', 'emea', 'apac',
  'usd', 'eur', 'inr', 'gbp', 'gdp', 'aqi', 'bmi', 'rpm', 'mph',
]);

const UNIT_MAP = {
  pct: '(%)',
  percent: '(%)',
  percentage: '(%)',
  c: '(°C)',
  celsius: '(°C)',
  degc: '(°C)',
  f: '(°F)',
  fahrenheit: '(°F)',
  degf: '(°F)',
  hpa: '(hPa)',
  kpa: '(kPa)',
  kmh: '(km/h)',
  kph: '(km/h)',
  mph: '(mph)',
  ms: '(m/s)',
  mm: '(mm)',
  cm: '(cm)',
  km: '(km)',
  mi: '(mi)',
  kg: '(kg)',
  kgs: '(kg)',
  lb: '(lb)',
  lbs: '(lb)',
  gm: '(g)',
  gms: '(g)',
  usd: '(USD)',
  eur: '(EUR)',
  inr: '(INR)',
  gbp: '(GBP)',
  hrs: '(hrs)',
  hr: '(hr)',
  min: '(min)',
  sec: '(sec)',
};

const DROP_SUFFIX_RE = /_(90d|30d|60d|12m|7d|flag|ind|bin|bool|num|val)$/i;

export function humanizeLabel(name) {
  if (!name) return '';
  let s = String(name).trim();
  if (s === 'Record_Volume') return 'Record Count';
  if (s === 'Predicted_Target') return 'Expected Result';
  if (s === 'Prediction_Delta') return 'Difference from Expected';
  if (s === 'Priority_Tier') return 'Status';
  if (s === 'Row_Prescription') return 'What To Do Next';
  if (s === 'Action_Category') return 'Focus Area';
  s = s.replace(DROP_SUFFIX_RE, '');
  // Extract trailing unit suffix BEFORE camelCase splitting (so _hPa stays (hPa))
  let unit = '';
  const parts = s.split(/[_\-\s]+/).filter(Boolean);
  if (parts.length >= 2 && UNIT_MAP[parts[parts.length - 1].toLowerCase()]) {
    unit = ` ${UNIT_MAP[parts[parts.length - 1].toLowerCase()]}`;
    parts.pop();
  }
  const tokens = parts
    .join(' ')
    .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
    .split(/\s+/)
    .filter(Boolean);
  if (!tokens.length) return String(name);
  const words = tokens.map((w) =>
    ACRONYMS.has(w.toLowerCase()) ? w.toUpperCase() : w.charAt(0).toUpperCase() + w.slice(1).toLowerCase()
  );
  return `${words.join(' ')}${unit}`.trim();
}
