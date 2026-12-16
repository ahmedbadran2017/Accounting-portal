// Shared bits for the investors screens: language picker, number and month
// formatting, and the API path. Kept here so the five screens say a month or a
// sum the same way.
import { useI18n } from "vue-i18n";

export const A = "accounting_portal.api.investors";

const MONTHS = {
  en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
  ar: ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"],
  fr: ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
};

export function useInv() {
  const { locale } = useI18n();
  const L = (en, ar, fr) => (locale.value === "ar" ? ar : locale.value === "fr" ? fr : en);
  const lang = () => (MONTHS[locale.value] ? locale.value : "en");
  const fmt = (n, d = 0) => (n === null || n === undefined || Number.isNaN(Number(n)) ? "—"
    : new Intl.NumberFormat("en-US", { maximumFractionDigits: d, minimumFractionDigits: d }).format(n));
  const signed = (n, d = 0) => (n === null || n === undefined ? "—" : (n < 0 ? "−" : "") + fmt(Math.abs(n), d));
  const monthName = (ym, year = true) => {
    if (!ym) return "—";
    const m = MONTHS[lang()][Number(ym.slice(5, 7)) - 1];
    return year ? `${m} ${ym.slice(0, 4)}` : m;
  };
  const dateStr = (d) => (d ? `${Number(d.slice(8, 10))} ${monthName(d.slice(0, 7))}` : "—");
  const period = (a, b) => (a && b ? (a.slice(0, 7) === b.slice(0, 7) ? monthName(a.slice(0, 7))
    : `${monthName(a.slice(0, 7), a.slice(0, 4) !== b.slice(0, 4))} – ${monthName(b.slice(0, 7))}`) : "—");
  const FLAG = {
    open: () => L("month not finished", "الشهر لسه ماخلصش", "mois en cours"),
    courier_missing: () => L("Cathedis bill not booked", "فاتورة Cathedis مش متسجلة", "facture Cathedis manquante"),
    ads_low: () => L("ads look incomplete", "الإعلانات ناقصة", "pub incomplète"),
    cogs_high: () => L("cost of goods above 80%", "تكلفة البضاعة فوق 80%", "coût > 80 %"),
    rate_missing: () => L("exchange rate missing", "سعر الصرف مش متسجل", "taux de change manquant"),
  };
  const flagText = (f) => (FLAG[f] ? FLAG[f]() : f);
  const STATUS = {
    open: { t: () => L("open", "مفتوحة", "ouvert"), c: "bg-tone-mutebg text-tone-mute" },
    ready: { t: () => L("ready to close", "جاهزة للإقفال", "prêt"), c: "bg-tone-goodbg text-tone-good" },
    blocked: { t: () => L("missing bills", "ناقصها فواتير", "factures manquantes"), c: "bg-tone-warnbg text-tone-warn" },
    closed: { t: () => L("closed", "اتقفلت", "clôturé"), c: "bg-tone-infobg text-tone-info" },
    posted: { t: () => L("closed · booked", "اتقفلت واتقيدت", "clôturé · comptabilisé"), c: "bg-tone-infobg text-tone-info" },
  };
  const statusText = (s) => (STATUS[s] ? STATUS[s].t() : s);
  const statusClass = (s) => (STATUS[s] ? STATUS[s].c : "");
  return { L, fmt, signed, monthName, dateStr, period, flagText, statusText, statusClass, locale };
}
