<template>
  <Teleport to="body">
  <div class="inv-overlay fixed inset-0 z-[110] flex items-start justify-center p-4 sm:p-8 overflow-y-auto" style="background:rgba(28,25,23,.45)" @click.self="$emit('close')">
    <div class="w-full max-w-[820px] my-4">
      <div class="no-print flex items-center gap-2 bg-white rounded-t-[16px] px-4 py-2.5 border-b border-line flex-wrap">
        <div class="text-lead font-bold">{{ L("Investor statement", "كشف حساب المستثمر", "Relevé investisseur") }}</div>
        <div class="flex-1"></div>
        <div class="flex gap-1">
          <button v-for="x in ['ar', 'en', 'fr']" :key="x" type="button" class="h-8 px-2.5 rounded-full text-small font-semibold border"
                  :class="lng === x ? 'bg-ink text-white border-ink' : 'bg-white border-line-2'" @click="lng = x">{{ x.toUpperCase() }}</button>
        </div>
        <UiButton variant="primary" size="sm" icon="download" @click="print">{{ L("Save as PDF", "حفظ PDF", "Enregistrer en PDF") }}</UiButton>
        <button type="button" class="text-ink-3 hover:text-ink" :aria-label="L('Close', 'إغلاق', 'Fermer')" @click="$emit('close')"><Icon name="close" :size="18" /></button>
      </div>

      <div class="inv-print bg-white rounded-b-[16px] px-10 py-9 text-ink" :dir="lng === 'ar' ? 'rtl' : 'ltr'">
        <header class="flex justify-between items-start border-b-2 border-ink pb-4">
          <div>
            <div class="text-[24px] font-bold leading-tight">{{ T("Investor statement", "كشف حساب مستثمر", "Relevé d'investisseur") }}</div>
            <div class="text-small text-ink-2 mt-0.5">{{ T("Issued", "صدر في", "Émis le") }} {{ dS(today) }}</div>
          </div>
          <div class="text-end text-small leading-relaxed">
            <div class="text-[18px] font-extrabold" dir="ltr">Justyol</div>
            <div>{{ inv.company }}</div>
          </div>
        </header>

        <section class="grid grid-cols-2 gap-x-8 gap-y-1 text-base2 mt-4">
          <div><span class="text-ink-3">{{ T("Investor", "المستثمر", "Investisseur") }}: </span><strong>{{ inv.name }}</strong></div>
          <div><span class="text-ink-3">{{ T("Deal", "الاتفاق", "Accord") }}: </span>{{ inv.terms.deal === 'loan' ? T("loan", "قرض", "prêt") : T("Mudaraba", "مضاربة", "moudaraba") + " · " + (100 - inv.terms.operator_pct) + "% " + T("of his share's profit", "من ربح حصته", "du bénéfice de sa part") }}</div>
          <div><span class="text-ink-3">{{ T("Period", "الفترة", "Période") }}: </span>{{ months.length ? pS(months[0].month, months[months.length - 1].month) : "—" }}</div>
          <div v-if="inv.terms.end"><span class="text-ink-3">{{ T("Agreement", "مدة الاتفاق", "Accord") }}: </span>{{ pS(inv.terms.start.slice(0, 7), inv.terms.end.slice(0, 7)) }}</div>
          <div><span class="text-ink-3">{{ T("Currency", "العملة", "Devise") }}: </span>{{ T("US dollars", "دولار أمريكي", "dollars US") }}<template v-if="inv.currency !== 'USD'"> · {{ T("capital in", "رأس المال بـ", "capital en") }} {{ inv.currency }}</template></div>
        </section>

        <section class="grid grid-cols-4 gap-2.5 mt-5">
          <div class="border border-line-2 rounded-[10px] px-3 py-2.5"><div class="text-micro text-ink-3">{{ T("Capital standing", "رأس المال القائم", "Capital") }}</div><div class="text-[18px] font-bold tnum text-end" dir="ltr">{{ fmt(inv.capital) }} <span class="text-micro">{{ inv.currency }}</span></div></div>
          <div class="border border-line-2 rounded-[10px] px-3 py-2.5"><div class="text-micro text-ink-3">{{ closedOnly ? T("Your share, closed cycles", "نصيبك في الدورات المقفولة", "Votre part, cycles clôturés") : T("Your share, finished cycles", "نصيبك في الدورات المنتهية", "Votre part, cycles terminés") }}</div><div class="text-[18px] font-bold tnum text-end" dir="ltr">{{ signed(earned, 2) }}</div></div>
          <div class="border border-line-2 rounded-[10px] px-3 py-2.5"><div class="text-micro text-ink-3">{{ T("Paid to you", "اتصرف لك", "Versé") }}</div><div class="text-[18px] font-bold tnum text-end" dir="ltr">{{ fmt(inv.drawn_usd, 2) }}</div></div>
          <div class="bg-ink text-white rounded-[10px] px-3 py-2.5"><div class="text-micro text-white/70">{{ balance >= 0 ? T("Due to you", "الباقي لك", "Dû") : T("Paid ahead", "اتصرف لك زيادة", "Versé d'avance") }}</div><div class="text-[18px] font-bold tnum text-end" dir="ltr">{{ fmt(Math.abs(balance), 2) }}</div></div>
        </section>
        <div v-if="carried < 0" class="mt-2 text-small text-ink-2">{{ T("Loss carried forward: ", "خسارة مرحّلة: ", "Perte reportée : ") }}<span class="tnum font-semibold" dir="ltr">{{ signed(carried, 2) }}</span> {{ T("— it is made good from your next profitable cycles before anything more is paid.", "— بتتعوض من أرباح دوراتك الجاية قبل أي صرف جديد.", "— compensée par vos prochains cycles bénéficiaires avant tout versement.") }}</div>
        <div v-if="!closedOnly" class="mt-2 text-micro text-ink-3">{{ T("Provisional: these cycles are finished but not yet closed.", "مبدئي: الدورات دي خلصت بس لسه ما اتقفلتش.", "Provisoire : cycles terminés mais pas encore clôturés.") }}</div>

        <section class="mt-6">
          <h2 class="text-lead font-bold mb-1.5">{{ T("Cycles", "الدورات", "Cycles") }}</h2>
          <table class="w-full text-small st">
            <thead><tr>
              <th class="text-start">{{ T("Cycle", "الدورة", "Cycle") }}</th>
              <th class="text-end">{{ T("Venture profit", "ربح المشروع", "Bénéfice") }}</th>
              <th class="text-end">{{ T("Your slice", "ربح حصتك", "Votre part") }}</th>
              <th class="text-end">{{ T("Your amount", "نصيبك", "Votre montant") }}</th>
              <th class="text-start">{{ T("Status", "الحالة", "Statut") }}</th>
            </tr></thead>
            <tbody>
              <tr v-for="c in cycles" :key="c.from">
                <td>{{ pS(c.from.slice(0, 7), c.to.slice(0, 7)) }}</td>
                <td class="text-end tnum" dir="ltr">{{ signed(c.profit) }}</td>
                <td class="text-end tnum" dir="ltr">{{ signed(c.gross) }}<template v-if="c.carry_in"> ({{ signed(c.carry_in) }})</template></td>
                <td class="text-end tnum font-semibold" dir="ltr">{{ signed(c.amount, 2) }}</td>
                <td>{{ ST[c.status] ? ST[c.status]() : c.status }}</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section class="mt-5">
          <h2 class="text-lead font-bold mb-1.5">{{ T("Month by month", "شهر بشهر", "Mois par mois") }}</h2>
          <table class="w-full text-small st">
            <thead><tr>
              <th class="text-start">{{ T("Month", "الشهر", "Mois") }}</th>
              <th class="text-end">{{ T("Venture profit", "ربح المشروع", "Bénéfice") }}</th>
              <th class="text-end">{{ T("Your capital", "فلوسك", "Votre capital") }}</th>
              <th class="text-end">{{ T("Stock", "المخزون", "Stock") }}</th>
              <th class="text-end">{{ T("Slice", "الحصة", "Part") }}</th>
              <th class="text-end">{{ T("Your part", "نصيبك", "Votre part") }}</th>
            </tr></thead>
            <tbody>
              <tr v-for="m in months" :key="m.month">
                <td>{{ mN(m.month) }}</td>
                <td class="text-end tnum" dir="ltr">{{ signed(m.profit) }}</td>
                <td class="text-end tnum" dir="ltr">{{ fmt(m.capital_usd) }}</td>
                <td class="text-end tnum" dir="ltr">{{ fmt(m.stock_usd) }}</td>
                <td class="text-end tnum" dir="ltr">{{ fmt(m.share_pct, 1) }}%</td>
                <td class="text-end tnum" dir="ltr">{{ signed(m.investor) }}</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section class="mt-5">
          <h2 class="text-lead font-bold mb-1.5">{{ T("Your account movements", "حركة حسابك", "Vos mouvements") }}</h2>
          <table class="w-full text-small st">
            <thead><tr>
              <th class="text-start">{{ T("Date", "التاريخ", "Date") }}</th>
              <th class="text-start">{{ T("Description", "البيان", "Libellé") }}</th>
              <th class="text-end">{{ T("Amount", "المبلغ", "Montant") }}</th>
            </tr></thead>
            <tbody>
              <tr v-for="(m, i) in moves" :key="i">
                <td>{{ dS(m.date) }}</td>
                <td>{{ m.what }}</td>
                <td class="text-end tnum" dir="ltr">{{ m.amount > 0 ? '+' : '' }}{{ signed(m.amount, 2) }} {{ m.ccy }}</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section v-if="notes.length" class="mt-5 text-small">
          <div v-for="n in notes" :key="n.from"><strong>{{ pS(n.from.slice(0, 7), n.to.slice(0, 7)) }}:</strong> {{ n.note }}</div>
        </section>

        <footer class="mt-6 pt-3 border-t border-line-2 text-micro text-ink-2 leading-relaxed">
          {{ T("Venture profit = net sales + shipping − cost of goods − courier − advertising. The operator's running costs are not charged to the goods. Each month your slice is your capital, weighted by the days it was in, ÷ the counted stock; you receive your agreed part of that slice's profit. Figures from the company's books on the day of issue, in US dollars at that month's rate.",
               "ربح المشروع = صافي المبيعات + الشحن − تكلفة البضاعة − التوصيل − الإعلانات. مصاريف التشغيل على الشركة مش على البضاعة. كل شهر حصتك = فلوسك حسب الأيام اللي كانت شغالة فيها ÷ المخزون المجرود، وليك نسبتك المتفق عليها من ربح الحصة. الأرقام من دفاتر الشركة يوم إصدار الكشف، بالدولار على سعر كل شهر.",
               "Bénéfice = ventes nettes + livraison − coût des marchandises − livraison transporteur − publicité. Les frais de l'opérateur ne sont pas imputés. Votre part mensuelle = capital pondéré par jours ÷ stock compté ; vous recevez votre part convenue de son bénéfice. Chiffres des livres au jour d'émission, en dollars au taux du mois.") }}
        </footer>
      </div>
    </div>
  </div>
  </Teleport>
</template>

<script setup>
import { ref, computed } from "vue";
import Icon from "@/components/Icon.vue";
import UiButton from "@/components/UiButton.vue";
import { useInv } from "./useInv";

const props = defineProps({ inv: { type: Object, required: true } });
defineEmits(["close"]);
const { L, fmt, signed, locale } = useInv();

// the statement has its own language: the investor may not read the one the team works in
const lng = ref(locale.value === "fr" ? "fr" : locale.value === "en" ? "en" : "ar");
const T = (en, ar, fr) => (lng.value === "ar" ? ar : lng.value === "fr" ? fr : en);
const MN = {
  en: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
  ar: ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"],
  fr: ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
};
const mN = (ym) => `${MN[lng.value][Number(ym.slice(5, 7)) - 1]} ${ym.slice(0, 4)}`;
const dS = (d) => `${Number(d.slice(8, 10))} ${mN(d.slice(0, 7))}`;
const pS = (a, b) => (a === b ? mN(a) : `${mN(a)} – ${mN(b)}`);
const ST = {
  ready: () => T("finished, not closed", "خلصت، لسه ما اتقفلتش", "terminé"),
  blocked: () => T("finished, bills missing", "خلصت، ناقصها فواتير", "factures manquantes"),
  closed: () => T("closed", "مقفولة", "clôturé"),
  posted: () => T("closed", "مقفولة", "clôturé"),
};
const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);

const cycles = computed(() => props.inv.cycles.filter((c) => c.status !== "open"));
const months = computed(() => props.inv.months.filter((m) => cycles.value.some((c) => c.months.includes(m.month))));
const closedOnly = computed(() => cycles.value.length > 0 && cycles.value.every((c) => c.status === "closed" || c.status === "posted"));
const earned = computed(() => cycles.value.reduce((s, c) => s + c.amount, 0));
const balance = computed(() => earned.value - props.inv.drawn_usd);
const carried = computed(() => (cycles.value.length ? cycles.value[cycles.value.length - 1].carry_out : 0));
const notes = computed(() => cycles.value.filter((c) => c.note));
const moves = computed(() => {
  const start = props.inv.terms.start;
  const out = props.inv.moves.map((m) => ({ date: m.date, amount: m.amount, ccy: props.inv.currency,
    what: m.amount >= 0 ? T("Capital paid in", "دخول رأس مال", "Apport en capital") : T("Capital returned", "رجوع رأس مال", "Capital remboursé") }));
  for (const d of props.inv.draws) {
    if (d.date < start) continue;
    out.push({ date: d.date, amount: -d.amount, ccy: props.inv.profit_currency,
      what: d.amount >= 0 ? T("Profit paid", "صرف أرباح", "Bénéfice versé") : T("Profit credited", "أرباح متقيدة لك", "Bénéfice crédité") });
  }
  return out.sort((a, b) => (a.date < b.date ? -1 : 1));
});

function print() { window.print(); }
</script>

<style>
.inv-print table.st { border-collapse: separate; border-spacing: 0; }
.inv-print table.st th { font-size: 11px; font-weight: 600; color: #57534e; border-bottom: 1.5px solid #1c1917; padding: 5px 6px; }
.inv-print table.st td { border-bottom: 1px solid #e7e5e4; padding: 5px 6px; }
/* The overlay sits directly on <body> (Teleport), so print can drop the app and let
   the statement flow across as many A4 pages as it needs instead of clipping at one. */
@media print {
  @page { size: A4; margin: 12mm; }
  body > *:not(.inv-overlay) { display: none !important; }
  .inv-overlay { position: static !important; overflow: visible !important; background: none !important; padding: 0 !important; display: block !important; }
  .inv-overlay > div { max-width: none !important; margin: 0 !important; }
  .inv-print { padding: 0 !important; border-radius: 0 !important; }
  .inv-print tr { break-inside: avoid; }
  .no-print { display: none !important; }
}
</style>
