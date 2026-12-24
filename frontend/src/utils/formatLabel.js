const ACRONYMS = new Set([
  'id', 'nps', 'roas', 'roi', 'mrr', 'arr', 'aov', 'clv', 'ltv', 'gmv',
  'hr', 'it', 'ai', 'sku', 'url', 'api', 'usa', 'uk', 'eu', 'emea', 'apac',
  'usd', 'eur', 'inr', 'gbp', 'gdp', 'aqi', 'bmi', 'rpm', 'mph',
  'hiv', 'aids', 'tb', 'std', 'uti', 'copd', 'pcos', 'covid', 'bp', 'ecg', 'mri', 'ct', 'icu', 'ent', 'csat', 'kpi',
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

const SPORTS_TEAM_ABBR = {
  pak: 'Pakistan',
  ind: 'India',
  aus: 'Australia',
  eng: 'England',
  rsa: 'South Africa',
  nz: 'New Zealand',
  sl: 'Sri Lanka',
  ban: 'Bangladesh',
  afg: 'Afghanistan',
  wi: 'West Indies',
  zim: 'Zimbabwe',
  ire: 'Ireland',
  ned: 'Netherlands',
  sco: 'Scotland',
};
const SPORTS_STAT_TOKENS = new Set([
  'runs', 'run', 'wkts', 'wkt', 'wickets', 'wicket', 'score', 'scored',
  'overs', 'over', 'rr', 'nrr', 'sr', 'econ', 'economy', 'fours', 'sixes',
  'extras', 'balls', 'goals', 'goal', 'points', 'pts', 'wins', 'win',
  'losses', 'loss', 'margin', 'target', 'batting', 'bowling', 'innings',
]);
const SPORTS_STAT_LABEL_MAP = {
  wkts: 'Wickets',
  wkt: 'Wicket',
  rr: 'Run Rate',
  nrr: 'Net Run Rate',
  sr: 'Strike Rate',
  econ: 'Economy Rate',
  pts: 'Points',
};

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
  const isSports = tokens.some((w) => SPORTS_STAT_TOKENS.has(w.toLowerCase()));
  const words = tokens.map((w) => {
    const wl = w.toLowerCase();
    if (isSports && SPORTS_TEAM_ABBR[wl]) return SPORTS_TEAM_ABBR[wl];
    if (isSports && SPORTS_STAT_LABEL_MAP[wl]) return SPORTS_STAT_LABEL_MAP[wl];
    return ACRONYMS.has(wl) ? w.toUpperCase() : w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();
  });
  return `${words.join(' ')}${unit}`
    .replace(/\bHIV\s+AIDS\b/g, 'HIV / AIDS')
    .replace(/\(\s*°?\s*[cC]\s*\)/g, '(°C)')
    .replace(/\(\s*°?\s*[fF]\s*\)/g, '(°F)')
    .replace(/\(\s*[pP][cC][tT]\s*\)/g, '(%)')
    .trim();
}

const CURRENCY_KEYS = [
  'revenue', 'sales', 'profit', 'cost', 'charge', 'spend',
  'price', 'mrr', 'arr', 'amount', 'gmv', 'income', 'salary',
];

export function isCurrencyColumn(name = '') {
  const l = String(name).toLowerCase();
  return CURRENCY_KEYS.some((k) => l.includes(k));
}

export function formatMetricValue(val, isCurrOrUnit = false, decimals = 2) {
  if (val === null || val === undefined || !Number.isFinite(Number(val))) return '—';
  const num = Number(val);
  const abs = Math.abs(num);
  let sym = '';
  let isPct = false;
  let dec = decimals;
  if (isCurrOrUnit && typeof isCurrOrUnit === 'object') {
    if (isCurrOrUnit.unit_type === 'currency') sym = isCurrOrUnit.currency_symbol || '$';
    else if (isCurrOrUnit.unit_type === 'percentage') isPct = true;
    else if (isCurrOrUnit.unit_type === 'probability') return `${Math.round(Math.max(0, Math.min(1, num)) * 100)}%`;
    else if (isCurrOrUnit.unit_type === 'rating') return `${num.toFixed(2)} / ${isCurrOrUnit.scale_max || 5}`;
    if (typeof isCurrOrUnit.decimals === 'number') dec = isCurrOrUnit.decimals;
  } else if (isCurrOrUnit === true) {
    sym = '$';
  }
  const body = abs.toLocaleString(undefined, {
    minimumFractionDigits: sym && dec === 2 ? 2 : 0,
    maximumFractionDigits: dec,
  });
  const sign = num < 0 ? '-' : '';
  if (isPct) return `${sign}${body}%`;
  return sym ? `${sign}${sym}${body}` : `${sign}${body}`;
}

export function formatSignedDelta(val, isCurrOrUnit = false) {
  if (val === null || val === undefined || !Number.isFinite(Number(val))) return '—';
  const num = Number(val);
  const abs = Math.abs(num);
  let sym = '';
  let isPct = false;
  let dec = 2;
  if (isCurrOrUnit && typeof isCurrOrUnit === 'object') {
    if (isCurrOrUnit.unit_type === 'currency') sym = isCurrOrUnit.currency_symbol || '$';
    else if (isCurrOrUnit.unit_type === 'percentage') isPct = true;
    if (typeof isCurrOrUnit.decimals === 'number') dec = isCurrOrUnit.decimals;
  } else if (isCurrOrUnit === true) {
    sym = '$';
  }
  const body = abs.toLocaleString(undefined, {
    minimumFractionDigits: sym && dec === 2 ? 2 : 0,
    maximumFractionDigits: dec,
  });
  const sign = num < 0 ? '-' : num > 0 ? '+' : '';
  if (isPct) return `${sign}${body}%`;
  return sym ? `${sign}${sym}${body}` : `${sign}${body}`;
}

const SKIP_ITEM_RE = /^(row[_\s-]*id|index|unnamed|sr[_\s.-]*no|s[_\s.-]*no|sl[_\s.-]*no|serial|id)$/i;
const PREFERRED_ITEM_PATTERNS = [
  ['product name', 100],
  ['item name', 98],
  ['service name', 96],
  ['patient name', 96],
  ['employee name', 96],
  ['student name', 96],
  ['match', 95],
  ['fixture', 94],
  ['customer name', 94],
  ['account name', 92],
  ['client name', 90],
  ['company name', 88],
  ['store name', 86],
  ['venue', 86],
  ['stadium', 85],
  ['ground', 85],
  ['sub-category', 84],
  ['sub category', 84],
  ['subcategory', 84],
  ['product', 82],
  ['tournament', 82],
  ['diagnosis', 80],
  ['condition', 78],
  ['treatment', 78],
  ['role', 76],
  ['job title', 76],
  ['order id', 74],
  ['transaction id', 74],
  ['invoice id', 74],
  ['ticket id', 74],
  ['case id', 74],
  ['sku', 72],
  ['title', 72],
  ['name', 70],
  ['city', 64],
  ['department', 62],
  ['category', 60],
  ['segment', 54],
  ['region', 50],
];

function isBinaryFlagValues(vals) {
  if (!vals.length) return true;
  const uniq = new Set(vals.map((v) => String(v).trim().toLowerCase()));
  if (uniq.size <= 2) {
    const flags = new Set(['0', '1', '0.0', '1.0', 'true', 'false', 'yes', 'no', 'y', 'n']);
    if ([...uniq].every((u) => flags.has(u))) return true;
  }
  return false;
}

export function pickDisplayItemCol(columns = [], rows = [], targetCol = '', preferredCol = null) {
  const internal = new Set([
    targetCol,
    'Predicted_Target',
    'Predicted_Confidence',
    'Prediction_Delta',
    'Priority_Tier',
    'Row_Prescription',
    'Action_Category',
  ]);
  const sampleRows = rows.slice(0, 40);
  if (preferredCol && columns.includes(preferredCol) && !internal.has(preferredCol)) {
    const pVals = sampleRows.map((r) => r?.[preferredCol]).filter((v) => v !== null && v !== undefined && v !== '');
    if (!isBinaryFlagValues(pVals)) return preferredCol;
  }
  const candidates = [];
  columns.forEach((col, idx) => {
    if (internal.has(col)) return;
    const low = String(col).trim().toLowerCase();
    const norm = low.replace(/[_\s-]+/g, ' ');
    if (SKIP_ITEM_RE.test(low)) return;
    if (norm.endsWith(' id') && !['order id', 'transaction id', 'invoice id', 'ticket id', 'case id'].includes(norm)) return;
    const vals = sampleRows.map((r) => r?.[col]).filter((v) => v !== null && v !== undefined && v !== '');
    if (!vals.length) return;
    if (isBinaryFlagValues(vals)) return; // Never pick raw 0/1 or Yes/No flags as Item label
    const allNums = vals.every((v) => typeof v === 'number');
    if (allNums) {
      const allInts = vals.every((v) => Number.isInteger(v));
      const uniqRatio = new Set(vals).size / vals.length;
      if (allInts && uniqRatio >= 0.85) return; // Skip sequential numeric IDs
    }
    let score = 0;
    for (const [pat, pts] of PREFERRED_ITEM_PATTERNS) {
      if (norm === pat) score = Math.max(score, pts);
      else if (norm.includes(pat)) score = Math.max(score, pts - 5);
    }
    if (!allNums && score === 0) score = 35 - Math.min(idx, 10);
    if (score > 0) candidates.push({ col, score, idx });
  });
  candidates.sort((a, b) => b.score - a.score || a.idx - b.idx);
  return candidates[0]?.col || null;
}

export function formatBinaryWord(val) {
  if (val === null || val === undefined) return '—';
  const s = String(val).trim().toLowerCase();
  if (['1', '1.0', 'true', 'yes', 'y'].includes(s)) return 'Yes';
  if (['0', '0.0', 'false', 'no', 'n'].includes(s)) return 'No';
  return String(val);
}

export function formatTargetClassValue(val, outcomeMeta) {
  if (val === null || val === undefined) return '—';
  const raw = String(val).trim();
  const lmap = outcomeMeta?.class_label_map;
  if (lmap && Object.prototype.hasOwnProperty.call(lmap, raw)) {
    return lmap[raw];
  }
  if (outcomeMeta?.is_true_yes_no || outcomeMeta?.is_binary_zero_one) {
    return formatBinaryWord(val);
  }
  return raw;
}

export function formatRowItemLabel(row, rowIdx, contextCol) {
  if (contextCol && row && row[contextCol] !== null && row[contextCol] !== undefined) {
    const raw = String(row[contextCol]).trim();
    if (raw !== '' && !['0', '1', '0.0', '1.0'].includes(raw)) {
      return raw;
    }
  }
  // Smart readable badge fallback (e.g. "Age 34 · Male") or "Record #1"
  if (row) {
    const keys = Object.keys(row);
    const ageKey = keys.find((k) => /^age$/i.test(k.trim()));
    const genderKey = keys.find((k) => /^(gender|sex)$/i.test(k.trim()));
    const bits = [];
    if (ageKey && row[ageKey] !== null && row[ageKey] !== undefined && row[ageKey] !== '') {
      bits.push(`Age ${row[ageKey]}`);
    }
    if (genderKey && row[genderKey] !== null && row[genderKey] !== undefined && row[genderKey] !== '') {
      const gv = String(row[genderKey]).trim();
      if (!['0', '1'].includes(gv)) bits.push(gv);
    }
    if (bits.length > 0) return bits.join(' · ');
  }
  return `Record #${rowIdx + 1}`;
}

export function formatProbabilityLabel(val, outcomeMeta) {
  if (val === null || val === undefined || !Number.isFinite(Number(val))) return '—';
  const pct = Math.round(Math.max(0, Math.min(1, Number(val))) * 100);
  const suffix = outcomeMeta?.expected_suffix || (outcomeMeta?.positive_class ? `likely: ${outcomeMeta.positive_class}` : 'chance');
  return `${pct}% ${suffix}`;
}

export function formatCallBadge(delta, prob, outcomeMeta) {
  const d = Number(delta);
  const p = Number(prob);
  const isMatch = Boolean(outcomeMeta?.is_match);
  if (!Number.isFinite(d)) return { label: '—', tone: 'neutral' };
  const surprise = Math.abs(d);
  if (surprise >= 0.7) return { label: isMatch ? 'Big upset' : 'Big surprise', tone: 'urgent' };
  if (Number.isFinite(p) && p >= 0.3 && p <= 0.7) return { label: isMatch ? 'Tight contest' : 'Mild surprise', tone: 'watch' };
  if (surprise >= 0.45) return { label: isMatch ? 'Unexpected' : 'Surprise', tone: 'watch' };
  return { label: 'As expected', tone: 'neutral' };
}
