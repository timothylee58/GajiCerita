"use client";

import { FormEvent, useState } from "react";

type Lang = "bm" | "en";
type Kind = "normal" | "rest" | "public_holiday";

interface ShiftForm {
  date: string;
  kind: Kind;
  hours: string;
  start: string;
  end: string;
}

interface Line {
  code: string;
  certainty: "sure" | "review" | "contract" | "info";
  amount: string;
  story_bm: string;
  story_en: string;
  rule_ids: string[];
}

interface Note {
  story_bm: string;
  story_en: string;
  rule_ids: string[];
}

interface Citation {
  rule_id: string;
  title_bm: string;
  title_en: string;
  text_bm: string;
  text_en: string;
  as_of: string;
  statute: string;
}

interface HandbookSection {
  title_bm: string;
  title_en: string;
  text_bm: string;
  text_en: string;
  as_of: string;
}

interface HandbookChapter {
  heading_bm: string;
  heading_en: string;
  sections: HandbookSection[];
}

interface Result {
  status: "calculated" | "abstained";
  abstain_bm: string | null;
  abstain_en: string | null;
  coverage_bm: string | null;
  coverage_en: string | null;
  rates_bm: string | null;
  rates_en: string | null;
  lines: Line[];
  notes: Note[];
  sure: string;
  review: string;
  contract: string;
  contributions: { code: string; story_bm: string; story_en: string; employee: string | null; employer: string | null }[];
  handbook: {
    title_bm: string;
    title_en: string;
    intro_bm: string;
    intro_en: string;
    blanks_bm: string[];
    blanks_en: string[];
    chapters: HandbookChapter[];
  } | null;
  citations: Citation[];
  disclaimer_bm: string;
  disclaimer_en: string;
}

const COPY = {
  bm: {
    lede: "Jumlah kerja lebih masa, hari rehat, dan cuti umum, dengan seksyen di sebelah angka.",
    territory: "Wilayah",
    peninsular: "Semenanjung dan Labuan",
    sabah: "Sabah",
    sarawak: "Sarawak",
    basis: "Asas gaji",
    monthly: "Bulan",
    weekly: "Minggu",
    daily: "Hari",
    hourly: "Jam",
    rate: "Kadar gaji (RM)",
    monthlyWages: "Gaji bulan untuk ambang RM4,000",
    hours: "Waktu biasa sehari",
    role: "Jenis kerja",
    general: "Pekerja am",
    manual: "Buruh manual",
    vehicle: "Pengendali kenderaan berenjin",
    supervise: "Penyelia buruh manual",
    vessel: "Pekerja kapal",
    domestic: "Pekerja domestik",
    date: "Tarikh",
    kind: "Jenis hari",
    normal: "Hari biasa",
    rest: "Hari rehat",
    holiday: "Cuti umum",
    worked: "Jam",
    add: "Tambah kehadiran",
    remove: "Buang",
    contract: "Kontrak meniru kadar Akta walaupun gaji melebihi RM4,000",
    handbook: "Jana buku panduan. Pelan yang dicadangkan ialah RM79. Prototaip ini tidak meminta bayaran.",
    calculate: "Kira",
    working: "Mengira…",
    more: "Butiran lanjut",
    already: "Jam lebih masa hari biasa yang sudah dibuat bulan ini",
    week: "Minggu bermula",
    monday: "Isnin",
    sunday: "Ahad",
    company: "Nama majikan, untuk buku panduan",
    empty: "Isi kadar dan sekurang-kurangnya satu kehadiran. Dua kehadiran pada tarikh yang sama dikira sebagai satu hari.",
    sure: "Jumlah statutori",
    review: "Perlu disemak, tidak dimasukkan",
    contractTotal: "Ikut kontrak, bukan hutang Akta",
    rates: "Kadar",
    notes: "Perhatian",
    contrib: "Caruman, berasingan daripada jumlah di atas",
    cite: "Rujukan",
    print: "Cetak",
    clock: "Masa masuk dan keluar, jika ada",
  },
  en: {
    lede: "Overtime, rest-day, and public-holiday pay, with the section beside the figure.",
    territory: "Territory",
    peninsular: "Peninsular and Labuan",
    sabah: "Sabah",
    sarawak: "Sarawak",
    basis: "Pay basis",
    monthly: "Month",
    weekly: "Week",
    daily: "Day",
    hourly: "Hour",
    rate: "Pay rate (RM)",
    monthlyWages: "Monthly wages for the RM4,000 line",
    hours: "Normal hours per day",
    role: "Kind of work",
    general: "General employee",
    manual: "Manual labour",
    vehicle: "Mechanically propelled vehicle",
    supervise: "Supervises manual labour",
    vessel: "Vessel",
    domestic: "Domestic employee",
    date: "Date",
    kind: "Kind of day",
    normal: "Normal day",
    rest: "Rest day",
    holiday: "Public holiday",
    worked: "Hours",
    add: "Add an attendance",
    remove: "Remove",
    contract: "The contract copies the Act's rates even above RM4,000",
    handbook: "Generate the handbook. The proposed plan is RM79. This prototype does not take payment.",
    calculate: "Calculate",
    working: "Calculating…",
    more: "More detail",
    already: "Normal-day overtime hours already worked this month",
    week: "Week starts",
    monday: "Monday",
    sunday: "Sunday",
    company: "Employer name, for the handbook",
    empty: "Enter a rate and at least one attendance. Two attendances on the same date count as one day.",
    sure: "Statutory total",
    review: "Needs review, not included",
    contractTotal: "Under the contract, not a debt under the Act",
    rates: "Rates",
    notes: "Notes",
    contrib: "Contributions, separate from the total above",
    cite: "Source",
    print: "Print",
    clock: "Clock-in and clock-out, if you have them",
  },
} as const;

const blankShift = (): ShiftForm => ({ date: "2026-12-28", kind: "normal", hours: "", start: "", end: "" });

function readError(detail: unknown, lang: Lang): string {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const text = detail.map((item) => {
      if (typeof item === "string") return item;
      if (!item || typeof item !== "object" || !("msg" in item)) return "";
      const record = item as { msg?: unknown; loc?: unknown };
      const loc = Array.isArray(record.loc) ? record.loc.filter((part) => part !== "body").join(".") : "";
      const msg = String(record.msg ?? "");
      return loc ? `${loc}: ${msg}` : msg;
    }).filter(Boolean).join(" ");
    if (text) return text;
  }
  if (detail && typeof detail === "object") {
    const record = detail as Record<string, unknown>;
    const preferred = record[lang];
    if (typeof preferred === "string" && preferred.trim()) return preferred;
    if (typeof record.en === "string" && record.en.trim()) return record.en;
    if (typeof record.bm === "string" && record.bm.trim()) return record.bm;
  }
  return lang === "bm"
    ? "Permintaan ditolak, tetapi pelayan tidak menghantar sebabnya."
    : "The request was rejected, but the server sent no reason.";
}

export default function Page() {
  const [lang, setLang] = useState<Lang>("bm");
  const t = COPY[lang];
  const [territory, setTerritory] = useState("peninsular");
  const [basis, setBasis] = useState("monthly");
  const [rate, setRate] = useState("2600");
  const [monthlyWages, setMonthlyWages] = useState("");
  const [normalHours, setNormalHours] = useState("8");
  const [role, setRole] = useState("general");
  const [contract, setContract] = useState(false);
  const [handbook, setHandbook] = useState(false);
  const [already, setAlready] = useState("0");
  const [week, setWeek] = useState("monday");
  const [company, setCompany] = useState("");
  const [shifts, setShifts] = useState<ShiftForm[]>([blankShift(), { ...blankShift(), hours: "" }]);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [openCite, setOpenCite] = useState<string | null>(null);

  function story(line: { story_bm: string; story_en: string }) {
    return lang === "bm" ? line.story_bm : line.story_en;
  }

  async function submit(event?: FormEvent) {
    event?.preventDefault();
    setLoading(true);
    setError(null);
    const payload = {
      territory,
      pay_basis: basis,
      rate,
      monthly_wages: basis === "monthly" || monthlyWages === "" ? null : monthlyWages,
      normal_hours_per_day: normalHours,
      role,
      contract_follows_statute: contract,
      include_handbook: handbook,
      ot_hours_already_this_month: already || "0",
      week_starts: week,
      company_name: company,
      shifts: shifts
        .filter((shift) => shift.hours !== "")
        .map((shift) => ({
          date: shift.date,
          kind: shift.kind,
          hours: shift.hours,
          start: shift.start || null,
          end: shift.end || null,
        })),
    };
    try {
      const response = await fetch("/api/calculate", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(payload),
      });
      const body = await response.json();
      if (!response.ok) {
        const detail = body.detail;
        setResult(null);
        setError(readError(detail, lang));
        return;
      }
      setResult(body as Result);
    } catch {
      setResult(null);
      setError(lang === "bm"
        ? "Pelayan kiraan tidak berjalan. Jalankan backend pada port 8000."
        : "The calculation server is not running. Start the backend on port 8000.");
    } finally {
      setLoading(false);
    }
  }

  function loadSplitDay() {
    setTerritory("peninsular");
    setBasis("monthly");
    setRate("2600");
    setRole("general");
    setShifts([
      { date: "2026-12-28", kind: "normal", hours: "6", start: "08:00", end: "14:00" },
      { date: "2026-12-28", kind: "normal", hours: "4", start: "18:00", end: "22:00" },
    ]);
  }

  const money = result?.status === "calculated"
    ? (result.contract !== "0.00" && result.contract !== "0" ? result.contract : result.sure)
    : null;
  const moneyLabel = result && result.contract !== "0.00" && result.contract !== "0" ? t.contractTotal : t.sure;

  return (
    <div className="shell">
      <header className="mast">
        <div>
          <h1>GajiCerita</h1>
          <p className="lede">{t.lede}</p>
        </div>
        <div className="lang" role="group" aria-label="Language">
          <button type="button" aria-pressed={lang === "bm"} onClick={() => setLang("bm")}>BM</button>
          <button type="button" aria-pressed={lang === "en"} onClick={() => setLang("en")}>EN</button>
        </div>
      </header>
      <div className="workspace">
        <form className="form-col" onSubmit={submit}>
          <label className="field"><span>{t.territory}</span>
            <select value={territory} onChange={(e) => setTerritory(e.target.value)}>
              <option value="peninsular">{t.peninsular}</option>
              <option value="sabah">{t.sabah}</option>
              <option value="sarawak">{t.sarawak}</option>
            </select>
          </label>
          <div className="row">
            <label className="field"><span>{t.basis}</span>
              <select value={basis} onChange={(e) => setBasis(e.target.value)}>
                <option value="monthly">{t.monthly}</option>
                <option value="weekly">{t.weekly}</option>
                <option value="daily">{t.daily}</option>
                <option value="hourly">{t.hourly}</option>
              </select>
            </label>
            <label className="field"><span>{t.rate}</span>
              <input inputMode="decimal" value={rate} onChange={(e) => setRate(e.target.value)} required />
            </label>
          </div>
          {basis !== "monthly" && (
            <label className="field"><span>{t.monthlyWages}</span>
              <input inputMode="decimal" value={monthlyWages} onChange={(e) => setMonthlyWages(e.target.value)} required />
            </label>
          )}
          <div className="row">
            <label className="field"><span>{t.hours}</span>
              <input inputMode="decimal" value={normalHours} onChange={(e) => setNormalHours(e.target.value)} required />
            </label>
            <label className="field"><span>{t.role}</span>
              <select value={role} onChange={(e) => setRole(e.target.value)}>
                <option value="general">{t.general}</option>
                <option value="manual">{t.manual}</option>
                <option value="vehicle">{t.vehicle}</option>
                <option value="supervise_manual">{t.supervise}</option>
                <option value="vessel">{t.vessel}</option>
                <option value="domestic">{t.domestic}</option>
              </select>
            </label>
          </div>
          {shifts.map((shift, index) => (
            <fieldset className="shift" key={index}>
              <label className="field"><span>{t.date}</span>
                <input type="date" value={shift.date} onChange={(e) => update(index, { date: e.target.value })} required />
              </label>
              <label className="field"><span>{t.kind}</span>
                <select value={shift.kind} onChange={(e) => update(index, { kind: e.target.value as Kind })}>
                  <option value="normal">{t.normal}</option>
                  <option value="rest">{t.rest}</option>
                  <option value="public_holiday">{t.holiday}</option>
                </select>
              </label>
              <label className="field"><span>{t.worked}</span>
                <input inputMode="decimal" value={shift.hours} onChange={(e) => update(index, { hours: e.target.value })} />
              </label>
            </fieldset>
          ))}
          <button className="text-button" type="button" onClick={() => setShifts([...shifts, blankShift()])}>{t.add}</button>
          <label className="check"><input type="checkbox" checked={contract} onChange={(e) => setContract(e.target.checked)} /><span>{t.contract}</span></label>
          <label className="check"><input type="checkbox" checked={handbook} onChange={(e) => setHandbook(e.target.checked)} /><span>{t.handbook}</span></label>
          <details>
            <summary>{t.more}</summary>
            <label className="field"><span>{t.already}</span>
              <input inputMode="decimal" value={already} onChange={(e) => setAlready(e.target.value)} />
            </label>
            <label className="field"><span>{t.week}</span>
              <select value={week} onChange={(e) => setWeek(e.target.value)}>
                <option value="monday">{t.monday}</option>
                <option value="sunday">{t.sunday}</option>
              </select>
            </label>
            <label className="field"><span>{t.company}</span>
              <input value={company} onChange={(e) => setCompany(e.target.value)} maxLength={120} />
            </label>
            <p className="meta">{t.clock}</p>
            {shifts.map((shift, index) => (
              <div className="row" key={`clock-${index}`}>
                <input aria-label="start" placeholder="08:00" value={shift.start} onChange={(e) => update(index, { start: e.target.value })} />
                <input aria-label="end" placeholder="17:00" value={shift.end} onChange={(e) => update(index, { end: e.target.value })} />
              </div>
            ))}
          </details>
          <div className="actions">
            <button className="primary" type="submit" disabled={loading}>{loading ? t.working : t.calculate}</button>
            <button className="text-button" type="button" onClick={() => window.print()}>{t.print}</button>
          </div>
          <div className="examples">
            <button type="button" onClick={loadSplitDay}>{lang === "bm" ? "Dua syif, satu hari" : "Two shifts, one day"}</button>
            <button type="button" onClick={() => { setRate("5500"); setRole("general"); setShifts([{ date: "2026-12-28", kind: "normal", hours: "10", start: "", end: "" }]); }}>
              {lang === "bm" ? "Eksekutif RM5,500" : "Executive RM5,500"}
            </button>
            <button type="button" onClick={() => setTerritory("sabah")}>Sabah</button>
          </div>
        </form>
        <section className="work" aria-live="polite">
          <h2>{lang === "bm" ? "Kiraan" : "Working"}</h2>
          {!result && !error && <p>{t.empty}</p>}
          {error && <p className="error" role="alert">{error}</p>}
          {result?.status === "abstained" && <p>{story({ story_bm: result.abstain_bm ?? "", story_en: result.abstain_en ?? "" })}</p>}
          {result?.status === "calculated" && (
            <>
              {result.coverage_bm && <p>{story({ story_bm: result.coverage_bm, story_en: result.coverage_en ?? "" })}</p>}
              {result.rates_bm && <p><span className="tag">{t.rates}</span> {story({ story_bm: result.rates_bm, story_en: result.rates_en ?? "" })}</p>}
              {result.lines.map((line, index) => (
                <article className="line" key={`${line.code}-${index}`}>
                  <p>{story(line)}</p>
                  {line.certainty !== "info" && <strong className={`figure ${line.certainty === "review" ? "review" : "sure"}`}>RM{line.amount}</strong>}
                </article>
              ))}
              <div className="total draw sure">
                <span>{moneyLabel}</span>
                <span className="figure">RM{money}</span>
              </div>
              {result.review !== "0.00" && result.review !== "0" && (
                <p className="review">{t.review}: RM{result.review}</p>
              )}
              {result.notes.length > 0 && (
                <div>
                  <p className="tag">{t.notes}</p>
                  {result.notes.map((note, index) => <p className="note" key={index}>{story(note)}</p>)}
                </div>
              )}
              {result.contributions.length > 0 && (
                <div>
                  <p className="tag">{t.contrib}</p>
                  {result.contributions.map((row) => <p key={row.code}>{story(row)}</p>)}
                </div>
              )}
              <div>
                {result.citations.map((cite) => (
                  <p key={cite.rule_id}>
                    <button className="text-button" type="button" onClick={() => setOpenCite(openCite === cite.rule_id ? null : cite.rule_id)}>
                      {t.cite}: {lang === "bm" ? cite.title_bm : cite.title_en}
                    </button>
                    {openCite === cite.rule_id && (
                      <span className="meta"> {lang === "bm" ? cite.text_bm : cite.text_en} ({cite.statute}, {cite.as_of})</span>
                    )}
                  </p>
                ))}
              </div>
            </>
          )}
          {result?.handbook && (
            <article className="handbook">
              <h2>{lang === "bm" ? result.handbook.title_bm : result.handbook.title_en}</h2>
              <p>{lang === "bm" ? result.handbook.intro_bm : result.handbook.intro_en}</p>
              <ul>{(lang === "bm" ? result.handbook.blanks_bm : result.handbook.blanks_en).map((blank) => <li key={blank}>{blank}</li>)}</ul>
              {result.handbook.chapters.map((chapter) => (
                <section key={chapter.heading_en}>
                  <h3>{lang === "bm" ? chapter.heading_bm : chapter.heading_en}</h3>
                  {chapter.sections.map((section) => (
                    <p key={section.title_en}>
                      <strong>{lang === "bm" ? section.title_bm : section.title_en}. </strong>
                      {lang === "bm" ? section.text_bm : section.text_en}
                      <span className="meta"> {section.as_of}</span>
                    </p>
                  ))}
                </section>
              ))}
            </article>
          )}
        </section>
      </div>
      <footer className="foot">
        <p>{result ? (lang === "bm" ? result.disclaimer_bm : result.disclaimer_en) : (lang === "bm"
          ? "Prototaip. Bukan nasihat undang-undang. Harga yang dicadangkan: RM29 sebulan untuk kiraan, RM79 dengan buku panduan. Halaman ini tidak mengambil bayaran."
          : "Prototype. Not legal advice. Proposed price: RM29 a month for the calculation, RM79 with the handbook. This page does not take payment.")}</p>
      </footer>
    </div>
  );

  function update(index: number, patch: Partial<ShiftForm>) {
    setShifts(shifts.map((shift, i) => (i === index ? { ...shift, ...patch } : shift)));
  }
}
