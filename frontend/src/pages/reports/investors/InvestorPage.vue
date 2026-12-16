<template>
  <div class="space-y-3.5">
    <button type="button" class="text-small font-semibold text-accent inline-flex items-center gap-1" @click="$emit('back')">
      <Icon name="chev" :size="13" class="rotate-180 rtl:rotate-0" color="#0f766e" />{{ L("All investors", "كل المستثمرين", "Tous les investisseurs") }}
    </button>

    <div v-if="loading && !d" class="py-16 text-center text-small text-ink-muted">{{ L("Loading…", "جاري التحميل…", "Chargement…") }}</div>
    <div v-else-if="err && !d" class="py-16 text-center text-small text-tone-bad">{{ L("Load failed", "التحميل فشل", "Échec du chargement") }} — {{ err }}</div>

    <template v-else-if="d">
      <!-- who, and the four numbers -->
      <div class="rounded-card bg-ink text-white px-5 py-4 space-y-4">
        <div class="flex items-start gap-3 flex-wrap">
          <div class="min-w-0">
            <div class="text-[22px] font-bold leading-tight">{{ d.name }}</div>
            <div class="text-small text-white/70 mt-0.5">
              {{ d.terms.deal === 'loan' ? L("Loan", "قرض", "Prêt") : L("Mudaraba", "مضاربة", "Moudaraba") }}
              · {{ d.company }} · {{ d.account.split(' - ')[0] }}
              <template v-if="d.profit_account"> · {{ L("profit on", "الأرباح على", "bénéfices sur") }} {{ d.profit_account.split(' - ')[0] }}</template>
              · {{ L("counted from", "الحساب من", "compté depuis") }} {{ monthName(d.terms.start.slice(0, 7)) }}
              <template v-if="d.terms.end"> · {{ L("ends", "ينتهي", "se termine") }} {{ monthName(d.terms.end.slice(0, 7)) }}</template>
            </div>
          </div>
          <div class="flex-1"></div>
          <div class="flex gap-2 flex-wrap">
            <button type="button" class="h-9 px-3.5 rounded-full border border-white/25 text-small font-semibold hover:bg-white/10" @click="showStatement = true">
              {{ L("Statement PDF", "كشف حساب PDF", "Relevé PDF") }}</button>
            <button type="button" class="h-9 px-3.5 rounded-full border border-white/25 text-small font-semibold hover:bg-white/10" @click="showTerms = true">
              {{ L("Terms", "الشروط", "Conditions") }}</button>
            <button v-if="d.can_manage" type="button" class="h-9 px-3.5 rounded-full bg-sale text-white text-small font-semibold hover:opacity-90" @click="showPayout = true">
              {{ L("Record a payout", "تسجيل صرف", "Enregistrer un versement") }}</button>
          </div>
        </div>
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div class="rounded-[12px] bg-white/[.07] px-3.5 py-3">
            <div class="text-micro text-white/70">{{ L("Capital standing", "رأس المال القائم", "Capital en place") }}</div>
            <div class="text-display font-extrabold tnum" dir="ltr">{{ fmt(d.capital) }} <span class="text-small text-white/60">{{ d.currency }}</span></div>
            <div class="text-micro text-white/70">{{ L("in", "دخل", "entré") }} <span class="tnum" dir="ltr">{{ fmt(d.capital_in) }}</span><template v-if="d.capital_out"> · {{ L("returned", "رجع له", "rendu") }} <span class="tnum" dir="ltr">{{ fmt(d.capital_out) }}</span></template></div>
          </div>
          <div class="rounded-[12px] bg-white/[.07] px-3.5 py-3">
            <div class="text-micro text-white/70">{{ L("His slice of the stock", "حصته من المخزون", "Sa part du stock") }}</div>
            <div class="text-display font-extrabold tnum" dir="ltr">{{ lastMonth ? fmt(lastMonth.share_pct, 1) + '%' : '—' }}</div>
            <div class="text-micro text-white/70">{{ L("× his part", "× نصيبه", "× sa part") }} {{ fmt(100 - d.terms.operator_pct) }}% · {{ lastMonth ? monthName(lastMonth.month) : '' }}</div>
          </div>
          <div class="rounded-[12px] bg-white/[.07] px-3.5 py-3">
            <div class="text-micro text-white/70">{{ L("Paid to him", "اتصرف له", "Versé") }}</div>
            <div class="text-display font-extrabold tnum" dir="ltr">{{ fmt(d.drawn_usd) }} <span class="text-small text-white/60">USD</span></div>
            <div class="text-micro text-white/70">
              <template v-if="d.drawn_before_usd">+ <span class="tnum" dir="ltr">{{ fmt(d.drawn_before_usd) }}</span> {{ L("before his start (2025 statement)", "قبل بداية الحساب (كشف 2025)", "avant le début") }}</template>
              <template v-else>{{ d.draws.length }} {{ L("payments", "دفعة", "versements") }}</template>
            </div>
          </div>
          <div class="rounded-[12px] px-3.5 py-3" style="background:rgba(243,199,101,.14)">
            <div class="text-micro" style="color:#f3c765">{{ L("Owed to him", "مستحق له", "Dû") }}</div>
            <template v-if="closedCount">
              <div class="text-display font-extrabold tnum" :style="{ color: d.balance_closed < 0 ? '#fca5a5' : '#f3c765' }" dir="ltr">{{ signed(d.balance_closed) }} <span class="text-small">USD</span></div>
              <div class="text-micro text-white/70">{{ L("closed cycles less what was paid", "الدورات المقفولة ناقص اللي اتصرف", "cycles clôturés − versé") }}</div>
            </template>
            <template v-else>
              <div class="text-lead font-bold pt-1" style="color:#f3c765">{{ L("After a cycle is closed", "بعد إقفال دورة", "Après une clôture") }}</div>
              <div class="text-micro text-white/70">{{ L("if the ready cycles closed today:", "لو الدورات الجاهزة اتقفلت النهارده:", "si on clôturait :") }} <span class="tnum" dir="ltr">{{ signed(d.balance_if_closed) }}</span></div>
            </template>
          </div>
        </div>
      </div>

      <div v-if="d.ended && Math.abs(d.capital) > 0.01" class="rounded-card px-4 py-2.5 border border-tone-warnline bg-tone-warnbg text-small text-ink-2">
        <strong class="text-tone-warn">{{ L("Agreement ended", "الاتفاق انتهى", "Accord terminé") }}</strong> {{ L("in", "في", "en") }} {{ monthName(d.terms.end.slice(0, 7)) }} —
        {{ L("his capital still in is due back to him:", "رأس ماله اللي لسه موجود لازم يترد له:", "son capital restant lui est dû :") }} <span class="tnum font-bold" dir="ltr">{{ fmt(d.capital) }} {{ d.currency }}</span>.
        {{ L("No profit is counted after that month.", "مفيش ربح بيتحسب له بعد الشهر دا.", "Aucun bénéfice compté après.") }}
      </div>
      <div v-else-if="d.ends_soon" class="rounded-card px-4 py-2.5 border border-line bg-app-warm2 text-small text-ink-2">
        {{ L("His agreement ends in", "اتفاقه بينتهي في", "Son accord se termine en") }} <strong>{{ monthName(d.terms.end.slice(0, 7)) }}</strong> — {{ L("plan to return", "جهّز رد", "prévoir de rendre") }} <span class="tnum font-bold" dir="ltr">{{ fmt(d.capital) }} {{ d.currency }}</span>.
      </div>
      <div v-if="d.suspect && d.suspect.length" class="rounded-card px-4 py-2.5 border border-tone-warnline bg-tone-warnbg text-small text-ink-2">
        <span class="font-bold text-tone-warn">{{ L("Check:", "راجع:", "À vérifier :") }}</span>{{ " " }}
        <span v-for="s in d.suspect" :key="s.b">{{ s.a }} ({{ dateStr(s.date_a) }}) {{ L("and", "و", "et") }} {{ s.b }} ({{ dateStr(s.date_b) }}) {{ L("move the same", "بنفس المبلغ", "même montant") }} <span class="tnum" dir="ltr">{{ signed(s.amount) }} {{ s.currency }}</span>, {{ L("one has no description — a duplicate would leave his capital understated.", "واحدة من غير بيان — لو مكررة يبقى رأس ماله أقل من الحقيقة.", "l'un sans libellé — un doublon sous-estimerait son capital.") }}</span>
      </div>

      <div class="grid lg:grid-cols-[minmax(0,1fr)_340px] gap-3.5 items-start">
        <!-- his months -->
        <div class="bg-white border border-line rounded-card shadow-card overflow-hidden">
          <div class="px-4 py-3 border-b border-line-hair flex items-center gap-2 flex-wrap">
            <span class="text-lead font-bold">{{ L("Month by month", "شهر بشهر", "Mois par mois") }}</span>
            <span class="text-micro text-ink-3">USD</span>
            <div class="flex-1"></div>
            <button type="button" class="text-small font-semibold text-accent" @click="$emit('venture')">{{ L("where the venture profit comes from", "ربح المشروع جاي منين", "d'où vient le bénéfice") }}</button>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-base2">
              <thead><tr class="bg-app-warm2 text-micro font-bold text-ink-3 whitespace-nowrap">
                <th class="px-4 py-2 text-start">{{ L("Month", "الشهر", "Mois") }}</th>
                <th class="px-3 py-2 text-end">{{ L("Venture profit", "ربح المشروع", "Bénéfice") }}</th>
                <th class="px-3 py-2 text-end">{{ L("His capital", "فلوسه", "Son capital") }}</th>
                <th class="px-3 py-2 text-end">{{ L("Stock", "المخزون", "Stock") }}</th>
                <th class="px-3 py-2 text-end">{{ L("Slice", "الحصة", "Part") }}</th>
                <th class="px-3 py-2 text-end">{{ L("Slice's profit", "ربح الحصة", "Bénéfice de la part") }}</th>
                <th class="px-3 py-2 text-end">{{ L("His part", "نصيبه", "Sa part") }}</th>
              </tr></thead>
              <tbody>
                <tr v-for="m in d.months" :key="m.month" class="border-t border-line-hair" :class="m.flags.includes('open') ? 'text-ink-3' : ''">
                  <td class="px-4 py-2">
                    {{ monthName(m.month) }}
                    <span v-for="f in m.flags.filter(x => x !== 'open')" :key="f" class="ms-1 text-micro font-bold px-1.5 rounded-full bg-tone-warnbg text-tone-warn" :title="flagText(f)">!</span>
                    <span v-if="m.flags.includes('open')" class="ms-1 text-micro">({{ flagText('open') }})</span>
                  </td>
                  <td class="px-3 py-2 text-end tnum" :class="m.profit < 0 ? 'text-tone-bad' : ''" dir="ltr">{{ signed(m.profit) }}</td>
                  <td class="px-3 py-2 text-end tnum" dir="ltr">{{ fmt(m.capital_usd) }}</td>
                  <td class="px-3 py-2 text-end tnum text-ink-3" dir="ltr">{{ fmt(m.stock_usd) }}</td>
                  <td class="px-3 py-2 text-end tnum" dir="ltr">{{ fmt(m.share_pct, 1) }}%</td>
                  <td class="px-3 py-2 text-end tnum" :class="m.gross < 0 ? 'text-tone-bad' : ''" dir="ltr">{{ signed(m.gross) }}</td>
                  <td class="px-3 py-2 text-end tnum font-bold" :class="m.investor < 0 ? 'text-tone-bad' : ''" dir="ltr">{{ signed(m.investor) }}</td>
                </tr>
                <tr v-if="!d.months.length"><td colspan="7" class="px-4 py-6 text-center text-small text-ink-3">{{ L("His count starts after the last finished month.", "حسابه بيبدأ بعد آخر شهر خلص.", "Son décompte commence plus tard.") }}</td></tr>
              </tbody>
            </table>
          </div>
          <div class="px-4 py-2.5 border-t border-line-hair text-micro text-ink-3">
            {{ L("Slice = his capital, weighted by the days it was in, ÷ the last stock count before the month. A loss month is not paid back: within a cycle it nets against the profit months.",
                 "الحصة = فلوسه حسب الأيام اللي كانت شغالة ÷ آخر جرد مخزون قبل الشهر. الشهر الخسران بيتخصم من الشهور الكسبانة جوه نفس الدورة.",
                 "Part = capital pondéré par les jours ÷ dernier inventaire. Un mois en perte se compense dans le cycle.") }}
          </div>
        </div>

        <!-- his cycles -->
        <div class="bg-white border border-line rounded-card shadow-card">
          <div class="px-4 py-3 border-b border-line-hair flex items-center gap-2">
            <span class="text-lead font-bold">{{ L("Cycles", "الدورات", "Cycles") }}</span>
            <span class="text-micro text-ink-3">{{ L("every", "كل", "tous les") }} {{ d.terms.cycle_months }} {{ L("months", "شهور", "mois") }}</span>
          </div>
          <div class="p-3 space-y-2">
            <div v-for="c in d.cycles.slice().reverse()" :key="c.from" class="rounded-[12px] border border-line px-3 py-2.5"
                 :class="c.status === 'open' ? 'border-dashed' : ''">
              <div class="flex items-center gap-2">
                <div class="font-bold text-base2">{{ period(c.from, c.to) }}</div>
                <span class="text-micro font-bold px-1.5 py-0.5 rounded-full" :class="statusClass(c.status)">{{ statusText(c.status) }}</span>
              </div>
              <div class="mt-1.5 grid grid-cols-2 gap-x-3 text-small">
                <span class="text-ink-3">{{ L("venture", "المشروع", "bénéfice") }}</span>
                <span class="text-end tnum" :class="c.profit < 0 ? 'text-tone-bad' : ''" dir="ltr">{{ signed(c.profit) }}</span>
                <template v-if="c.carry_in"><span class="text-ink-3">{{ L("loss carried in", "خسارة مرحّلة", "perte reportée") }}</span><span class="text-end tnum text-tone-bad" dir="ltr">{{ signed(c.carry_in) }}</span></template>
                <span class="text-ink-3">{{ c.status === 'open' ? L("his so far", "نصيبه لحد دلوقتي", "sa part à date") : L("his amount", "نصيبه", "sa part") }}</span>
                <span class="text-end tnum font-bold" :class="c.amount < 0 ? 'text-tone-bad' : ''" dir="ltr">{{ signed(c.amount) }}</span>
                <template v-if="c.carry_out"><span class="text-ink-3">{{ L("loss to next cycle", "خسارة للدورة الجاية", "perte reportée") }}</span><span class="text-end tnum text-tone-bad" dir="ltr">{{ signed(c.carry_out) }}</span></template>
                <template v-if="c.drawn"><span class="text-ink-3">{{ L("paid inside it", "اتصرف جواها", "versé pendant") }}</span><span class="text-end tnum" dir="ltr">{{ fmt(c.drawn) }}</span></template>
              </div>
              <div v-if="c.flags.filter(f => f !== 'open').length" class="mt-1.5 text-micro text-tone-warn">{{ c.flags.filter(f => f !== 'open').map(flagText).join(" · ") }}</div>
              <div v-if="c.pending_approval" class="mt-1 text-micro text-tone-warn">{{ L("Its entry is waiting for an approver (Activity).", "القيد مستني اعتماد (من Activity).", "Écriture en attente d'approbation.") }}</div>
              <div v-if="c.journal_entry" class="mt-1 text-micro text-ink-3">{{ L("booked as", "اتقيدت في", "comptabilisé :") }} {{ c.journal_entry }}</div>
              <div v-if="d.can_manage && c.status !== 'open'" class="mt-2 flex gap-2 flex-wrap">
                <UiButton v-if="c.from === nextToClose" variant="primary" size="xs" @click="closing = c">{{ L("Close this cycle", "إقفال الدورة", "Clôturer") }}</UiButton>
                <UiButton v-if="c.status === 'closed' && c.amount > 0 && !c.pending_approval" variant="secondary" size="xs" :disabled="busy" @click="postCycle(c)">{{ L("Book it", "قيدها", "Comptabiliser") }}</UiButton>
                <UiButton v-if="c.status === 'closed' && !c.pending_approval" variant="quiet" size="xs" :disabled="busy" @click="reopen(c)">{{ L("Reopen", "فتحها تاني", "Rouvrir") }}</UiButton>
              </div>
            </div>
            <div v-if="!d.cycles.length" class="text-small text-ink-3 px-1 py-3">{{ L("No cycle yet.", "مفيش دورات لسه.", "Aucun cycle.") }}</div>
            <div v-if="msg" class="text-small px-1" :class="msgBad ? 'text-tone-bad' : 'text-tone-good'">{{ msg }}</div>
          </div>
        </div>
      </div>

      <!-- every movement -->
      <div class="bg-white border border-line rounded-card shadow-card overflow-hidden">
        <div class="px-4 py-3 border-b border-line-hair flex items-center gap-2 flex-wrap">
          <span class="text-lead font-bold">{{ L("Every movement", "الحركة كلها", "Tous les mouvements") }}</span>
          <div class="flex-1"></div>
          <div class="flex gap-1.5">
            <button v-for="f in FILTERS" :key="f.k" type="button" class="h-8 px-3 rounded-full text-small font-semibold border"
                    :class="moveFilter === f.k ? 'bg-ink text-white border-ink' : 'bg-white border-line-2 text-ink-2'" @click="moveFilter = f.k">{{ f.t() }}</button>
          </div>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-base2">
            <thead><tr class="bg-app-warm2 text-micro font-bold text-ink-3 whitespace-nowrap">
              <th class="px-4 py-2 text-start">{{ L("Date", "التاريخ", "Date") }}</th>
              <th class="px-3 py-2 text-start">{{ L("What", "الحركة", "Quoi") }}</th>
              <th class="px-3 py-2 text-end">{{ L("Amount", "المبلغ", "Montant") }}</th>
              <th class="px-3 py-2 text-start">{{ L("Entry", "القيد", "Écriture") }}</th>
            </tr></thead>
            <tbody>
              <tr v-for="(m, i) in movements" :key="i" class="border-t border-line-hair">
                <td class="px-4 py-2 whitespace-nowrap">{{ dateStr(m.date) }}</td>
                <td class="px-3 py-2">
                  <span class="text-micro font-bold px-2 py-0.5 rounded-full" :class="m.cls">{{ m.label }}</span>
                  <span v-if="m.before" class="ms-1 text-micro text-ink-3">{{ L("before his start", "قبل بداية الحساب", "avant le début") }}</span>
                  <div v-if="m.note" class="text-micro text-ink-3 mt-0.5 truncate max-w-[420px]">{{ m.note }}</div>
                </td>
                <td class="px-3 py-2 text-end tnum font-semibold" dir="ltr">{{ m.amount > 0 ? '+' : '' }}{{ signed(m.amount, 2) }} <span class="text-micro text-ink-3">{{ m.ccy }}</span></td>
                <td class="px-3 py-2"><router-link v-if="docLink(m)" :to="docLink(m)" class="text-small text-accent font-mono">{{ m.voucher }}</router-link><span v-else class="text-small font-mono">{{ m.voucher }}</span></td>
              </tr>
              <tr v-if="!movements.length"><td colspan="4" class="px-4 py-6 text-center text-small text-ink-3">—</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>

    <CloseCycle v-if="closing" :inv="d" :cycle="closing" @close="closing = null" @done="afterWrite" />
    <TermsModal v-if="showTerms" :inv="d" @close="showTerms = false" @saved="afterWrite" />
    <PayoutModal v-if="showPayout" :inv="d" @close="showPayout = false" @done="afterWrite" />
    <InvestorStatement v-if="showStatement" :inv="d" @close="showStatement = false" />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from "vue";
import api from "@/services/api";
import Icon from "@/components/Icon.vue";
import UiButton from "@/components/UiButton.vue";
import { routeForDoc } from "@/utils/helpers";
import CloseCycle from "./CloseCycle.vue";
import TermsModal from "./TermsModal.vue";
import PayoutModal from "./PayoutModal.vue";
import InvestorStatement from "./InvestorStatement.vue";
import { A, useInv } from "./useInv";

const props = defineProps({ account: { type: String, required: true } });
defineEmits(["back", "venture"]);
const { L, fmt, signed, monthName, dateStr, period, flagText, statusText, statusClass } = useInv();

const loading = ref(true);
const err = ref("");
const d = ref(null);
const closing = ref(null);
const showTerms = ref(false);
const showPayout = ref(false);
const showStatement = ref(false);
const busy = ref(false);
const msg = ref("");
const msgBad = ref(false);
const moveFilter = ref("all");

const FILTERS = [
  { k: "all", t: () => L("All", "الكل", "Tout") },
  { k: "capital", t: () => L("Capital", "رأس مال", "Capital") },
  { k: "profit", t: () => L("Profit", "أرباح", "Bénéfices") },
];

const lastMonth = computed(() => {
  const ms = (d.value?.months || []).filter((m) => !m.flags.includes("open"));
  return ms.length ? ms[ms.length - 1] : (d.value?.months || [])[0];
});
// cycles close in order: a loss carried from one changes the next
const nextToClose = computed(() => ((d.value?.cycles || []).find((c) => c.status === "ready" || c.status === "blocked") || {}).from);
const closedCount = computed(() => (d.value?.cycles || []).filter((c) => c.status === "closed" || c.status === "posted").length);

const movements = computed(() => {
  if (!d.value) return [];
  const out = [];
  if (moveFilter.value !== "profit") {
    for (const m of d.value.moves) {
      out.push({ date: m.date, voucher: m.voucher, voucher_type: m.voucher_type, amount: m.amount, ccy: d.value.currency, note: m.note,
        label: m.amount >= 0 ? L("capital in", "دخول رأس مال", "apport") : L("capital returned", "رجوع رأس مال", "remboursement"),
        cls: m.amount >= 0 ? "bg-tone-goodbg text-tone-good" : "bg-tone-badbg text-tone-bad" });
    }
  }
  if (moveFilter.value !== "capital") {
    for (const m of d.value.draws) {
      out.push({ date: m.date, voucher: m.voucher, voucher_type: m.voucher_type, amount: -m.amount, ccy: d.value.profit_currency, note: m.note,
        before: m.date < d.value.terms.start,
        label: m.amount >= 0 ? L("profit paid", "صرف أرباح", "bénéfice versé") : L("profit credited", "أرباح متقيدة له", "bénéfice crédité"),
        cls: "bg-tone-warnbg text-tone-warn" });
    }
  }
  return out.sort((a, b) => (a.date < b.date ? 1 : -1));
});

function docLink(m) {
  try { return routeForDoc(m.voucher_type, m.voucher); } catch { return null; }
}

async function load() {
  loading.value = true; err.value = "";
  try { d.value = await api.call(`${A}.investor_statement`, { account: props.account }, { fresh: true }); }
  catch (e) { err.value = e?.message || String(e); }
  finally { loading.value = false; }
}

function afterWrite(text) {
  closing.value = null; showTerms.value = false; showPayout.value = false;
  if (text) { msg.value = text; msgBad.value = false; }
  load();
}

async function postCycle(c) {
  busy.value = true; msg.value = "";
  try {
    const r = await api.call(`${A}.post_cycle`, { name: c.record });
    msgBad.value = false;
    msg.value = r?.status === "Posted"
      ? L("Booked as ", "اتقيدت في ", "Comptabilisé : ") + (r.voucher_no || "")
      : L("Sent for approval.", "اتبعتت للاعتماد.", "Envoyé pour approbation.");
    await load();
  } catch (e) { msgBad.value = true; msg.value = e?.message || String(e); }
  finally { busy.value = false; }
}

async function reopen(c) {
  if (!window.confirm(L("Reopen this cycle? Its frozen figures are discarded and worked out again.", "تفتح الدورة تاني؟ الأرقام المتجمدة هتتمسح وتتحسب من جديد.", "Rouvrir ce cycle ?"))) return;
  busy.value = true; msg.value = "";
  try { await api.call(`${A}.reopen_cycle`, { name: c.record }); await load(); }
  catch (e) { msgBad.value = true; msg.value = e?.message || String(e); }
  finally { busy.value = false; }
}

watch(() => props.account, load);
onMounted(load);
</script>
