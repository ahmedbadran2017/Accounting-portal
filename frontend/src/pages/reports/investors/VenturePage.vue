<template>
  <div class="space-y-3.5">
    <button type="button" class="text-small font-semibold text-accent inline-flex items-center gap-1" @click="$emit('back')">
      <Icon name="chev" :size="13" class="rotate-180 rtl:rotate-0" color="#0f766e" />{{ L("Investors", "المستثمرين", "Investisseurs") }}
    </button>
    <div>
      <div class="text-title font-bold">{{ L("Venture profit, month by month", "ربح المشروع شهر بشهر", "Bénéfice de l'activité, mois par mois") }}</div>
      <div class="text-small text-ink-3">{{ L("One calculation for everybody — each investor takes his slice of it. Justyol Morocco's sales, with the advertising Maslak pays for them, in USD at each month's rate.",
        "حساب واحد للكل — كل مستثمر بياخد حصته منه. مبيعات Justyol Morocco ومعاها الإعلانات اللي Maslak بتدفعها، بالدولار على سعر كل شهر.",
        "Un seul calcul pour tous. Ventes de Justyol Morocco, avec la publicité payée par Maslak, en USD au taux du mois.") }}</div>
    </div>

    <div v-if="loading" class="py-16 text-center text-small text-ink-muted">{{ L("Loading…", "جاري التحميل…", "Chargement…") }}</div>
    <div v-else-if="err" class="py-16 text-center text-small text-tone-bad">{{ L("Load failed", "التحميل فشل", "Échec du chargement") }} — {{ err }}</div>

    <template v-else-if="d">
      <!-- the formula, with the finished months' totals -->
      <div class="grid grid-cols-2 md:grid-cols-5 gap-2.5">
        <div v-for="k in KPIS" :key="k.k" class="rounded-card px-3.5 py-3" :class="k.k === 'profit' ? 'bg-ink text-white' : 'bg-white border border-line shadow-card'">
          <div class="text-micro" :class="k.k === 'profit' ? 'text-white/70' : 'text-ink-3'">{{ k.t() }}</div>
          <div class="text-[20px] font-extrabold tnum text-end" :class="k.k === 'profit' && tot.profit < 0 ? 'text-[#fca5a5]' : ''" dir="ltr">{{ signed(k.v()) }}</div>
        </div>
      </div>
      <div class="text-micro text-ink-3">{{ L("Totals of the finished, complete months", "مجموع الشهور اللي خلصت وكاملة", "Totaux des mois complets") }}: {{ readyMonths.length ? period(readyMonths[0].month, readyMonths[readyMonths.length - 1].month) : "—" }}</div>

      <!-- profit per month -->
      <div class="bg-white border border-line rounded-card shadow-card px-4 py-3.5">
        <div class="flex items-center gap-2 flex-wrap mb-3">
          <span class="text-lead font-bold">{{ L("Profit each month", "الربح كل شهر", "Bénéfice par mois") }}</span>
          <span class="text-micro text-ink-3">{{ L("dark = profit · red = loss · dashed = month not complete", "غامق ربح · أحمر خسارة · منقّط الشهر مش كامل", "foncé = bénéfice · rouge = perte · pointillé = incomplet") }}</span>
        </div>
        <div class="grid gap-1.5" :style="{ gridTemplateColumns: `repeat(${d.months.length}, minmax(0, 1fr))` }">
          <div v-for="m in d.months" :key="m.month" class="flex flex-col" :title="`${monthName(m.month)}: ${signed(m.profit)} USD`">
            <div class="h-[110px] flex flex-col justify-end">
              <div v-if="m.profit >= 0" class="rounded-t-[5px]" :class="m.ready ? 'bg-ink' : 'border border-dashed border-ink-muted border-b-0'" :style="{ height: barH(m.profit) }"></div>
            </div>
            <div class="h-px bg-line-2"></div>
            <div class="h-[50px] flex flex-col">
              <div v-if="m.profit < 0" class="rounded-b-[5px]" :class="m.ready ? 'bg-sale' : 'border border-dashed border-sale border-t-0'" :style="{ height: barH(m.profit) }"></div>
            </div>
            <div class="text-micro text-ink-2 text-center pt-1">{{ monthName(m.month, false) }}</div>
          </div>
        </div>
      </div>

      <!-- the table -->
      <div class="bg-white border border-line rounded-card shadow-card overflow-hidden">
        <div class="overflow-x-auto">
          <table class="w-full text-base2">
            <thead><tr class="bg-app-warm2 text-micro font-bold text-ink-3 whitespace-nowrap">
              <th class="px-4 py-2 text-start">{{ L("Month", "الشهر", "Mois") }}</th>
              <th class="px-3 py-2 text-end">{{ L("Net sales", "صافي المبيعات", "Ventes nettes") }}</th>
              <th class="px-3 py-2 text-end">{{ L("+ Shipping", "+ الشحن", "+ Livraison") }}</th>
              <th class="px-3 py-2 text-end">{{ L("− Cost of goods", "− تكلفة البضاعة", "− Coût") }}</th>
              <th class="px-3 py-2 text-end">{{ L("− Cathedis", "− Cathedis", "− Cathedis") }}</th>
              <th class="px-3 py-2 text-end">{{ L("− Advertising", "− الإعلانات", "− Publicité") }}</th>
              <th class="px-3 py-2 text-end">{{ L("= Profit", "= الربح", "= Bénéfice") }}</th>
              <th class="px-3 py-2 text-start">{{ L("State", "الحالة", "État") }}</th>
            </tr></thead>
            <tbody>
              <tr v-for="m in d.months" :key="m.month" class="border-t border-line-hair" :class="m.ready ? '' : 'text-ink-2'">
                <td class="px-4 py-2 font-semibold whitespace-nowrap">{{ monthName(m.month) }}</td>
                <td class="px-3 py-2 text-end tnum" dir="ltr">{{ fmt(m.sales) }}</td>
                <td class="px-3 py-2 text-end tnum" dir="ltr">{{ fmt(m.shipping) }}</td>
                <td class="px-3 py-2 text-end tnum" dir="ltr">{{ fmt(m.cogs) }}<span v-if="m.sales" class="text-micro text-ink-3"> · {{ fmt(100 * m.cogs / m.sales) }}%</span></td>
                <td class="px-3 py-2 text-end tnum" dir="ltr"><span v-if="m.flags.includes('courier_missing')" class="text-tone-bad font-semibold">{{ L("not booked", "مش متسجل", "non saisi") }}</span><template v-else>{{ fmt(m.courier) }}</template></td>
                <td class="px-3 py-2 text-end tnum" dir="ltr" :title="`Morocco ${fmt(m.ads_morocco)} · Maslak ${fmt(m.ads_maslak)}`">{{ fmt(m.ads) }}</td>
                <td class="px-3 py-2 text-end tnum font-bold" :class="m.profit < 0 ? 'text-tone-bad' : ''" dir="ltr">{{ signed(m.profit) }}</td>
                <td class="px-3 py-2">
                  <span v-if="m.ready && !m.flags.length" class="text-micro font-bold px-2 py-0.5 rounded-full bg-tone-goodbg text-tone-good">{{ L("ready", "جاهز", "prêt") }}</span>
                  <span v-for="f in m.flags" :key="f" class="text-micro font-bold px-2 py-0.5 rounded-full me-1 inline-block"
                        :class="f === 'open' ? 'bg-tone-mutebg text-tone-mute' : f === 'cogs_high' ? 'bg-tone-warnbg text-tone-warn' : 'bg-tone-badbg text-tone-bad'">{{ flagText(f) }}</span>
                </td>
              </tr>
            </tbody>
            <tfoot><tr class="border-t-2 border-ink font-bold">
              <td class="px-4 py-2">{{ L("Finished months", "الشهور الجاهزة", "Mois complets") }}</td>
              <td class="px-3 py-2 text-end tnum" dir="ltr">{{ fmt(tot.sales) }}</td>
              <td class="px-3 py-2 text-end tnum" dir="ltr">{{ fmt(tot.shipping) }}</td>
              <td class="px-3 py-2 text-end tnum" dir="ltr">{{ fmt(tot.cogs) }}</td>
              <td class="px-3 py-2 text-end tnum" dir="ltr">{{ fmt(tot.courier) }}</td>
              <td class="px-3 py-2 text-end tnum" dir="ltr">{{ fmt(tot.ads) }}</td>
              <td class="px-3 py-2 text-end tnum" :class="tot.profit < 0 ? 'text-tone-bad' : ''" dir="ltr">{{ signed(tot.profit) }}</td>
              <td></td>
            </tr></tfoot>
          </table>
        </div>
        <div class="px-4 py-2.5 border-t border-line-hair text-micro text-ink-3 leading-relaxed">
          {{ L("Accounts:", "الحسابات:", "Comptes :") }}
          {{ L("sales", "المبيعات", "ventes") }} {{ acc('sales') }} ·
          {{ L("shipping", "الشحن", "livraison") }} {{ acc('shipping') }} ·
          {{ L("cost", "التكلفة", "coût") }} {{ acc('cogs') }} ·
          Cathedis {{ acc('courier') }} ·
          {{ L("ads", "الإعلانات", "pub") }} {{ acc('ads') }} + Maslak {{ acc('ads_src') }}.
          {{ L("Payroll, rent and software are the operator's, paid from his share. The 600.998 VAT return is not a sale. 2025 is not shown: its books were never corrected.",
               "المرتبات والإيجار والبرامج على التشغيل، من نصيبه. مرتجع TVA (600.998) مش مبيعات. 2025 مش ظاهرة لأن دفاترها ما اتصححتش.",
               "Salaires, loyer et logiciels sont à l'opérateur. Le remboursement de TVA 600.998 n'est pas une vente. 2025 n'est pas affiché.") }}
        </div>
      </div>

      <!-- the stock the shares are struck on -->
      <div class="bg-white border border-line rounded-card shadow-card">
        <div class="px-4 py-3 border-b border-line-hair">
          <div class="text-lead font-bold">{{ L("Stock counts", "جرد المخزون", "Inventaires") }}</div>
          <div class="text-micro text-ink-3">{{ L("An investor's slice = his capital ÷ the last count before the month. Counted figures, not the ledger: the ledger's stock still carries phantom units.",
            "حصة المستثمر = فلوسه ÷ آخر جرد قبل الشهر. أرقام مجرودة مش من الدفاتر، لأن مخزون الدفاتر لسه فيه وحدات وهمية.",
            "Part = capital ÷ dernier inventaire compté (pas le grand livre).") }}</div>
        </div>
        <div class="p-4 space-y-2">
          <div v-for="s in d.stock" :key="s.date" class="flex items-center gap-3 rounded-[12px] border border-line px-3.5 py-2.5">
            <div class="flex-1 min-w-0">
              <div class="font-bold text-base2">{{ dateStr(s.date) }}</div>
              <div class="text-micro text-ink-3 truncate">{{ s.source }}</div>
            </div>
            <div class="tnum font-extrabold text-lead" dir="ltr">{{ fmt(s.stock_usd) }} <span class="text-micro text-ink-3">USD</span></div>
            <button v-if="d.can_manage && d.stock.length > 1" type="button" class="text-micro text-tone-bad font-semibold" @click="removeSnap(s)">{{ L("remove", "حذف", "supprimer") }}</button>
          </div>
          <div v-if="d.can_manage" class="rounded-[12px] bg-app-warm2 p-3.5 space-y-2.5">
            <div class="text-base2 font-bold">{{ L("Record a new count", "تسجيل جرد جديد", "Nouvel inventaire") }}</div>
            <div class="grid sm:grid-cols-3 gap-2.5">
              <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Date", "التاريخ", "Date") }}</span>
                <input v-model="snap.date" type="date" class="fld fld-md w-full mt-1" dir="ltr" @change="loadBooks" /></label>
              <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Counted value, USD", "القيمة المجرودة بالدولار", "Valeur comptée, USD") }}</span>
                <input v-model.number="snap.stock_usd" type="number" min="0" class="fld fld-md w-full mt-1 tnum" dir="ltr" /></label>
              <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Source", "المصدر", "Source") }}</span>
                <input v-model="snap.source" class="fld fld-md w-full mt-1" :placeholder="L('the count file', 'ملف الجرد', 'fichier')" /></label>
            </div>
            <div v-if="books" class="text-micro text-ink-3">
              {{ L("For reference, the ledgers carry on that date:", "للمقارنة، الدفاتر شايلة في التاريخ دا:", "Pour référence, les livres portent :") }}
              <span v-for="r in books.rows" :key="r.company" class="me-2"><span class="tnum" dir="ltr">{{ fmt(r.usd) }} USD</span> {{ r.company }}</span>
              — {{ L("Maslak's figure still holds the 10M TRY stock plug.", "رقم Maslak لسه فيه الـ10 مليون ليرة المتسجلة غلط.", "Maslak inclut encore l'ajustement de 10 M TRY.") }}
            </div>
            <div class="flex items-center gap-2">
              <UiButton variant="primary" size="sm" :disabled="busy || !snap.date || !(snap.stock_usd > 0)" @click="saveSnap">{{ L("Save the count", "حفظ الجرد", "Enregistrer") }}</UiButton>
              <span v-if="msg" class="text-small" :class="msgBad ? 'text-tone-bad' : 'text-tone-good'">{{ msg }}</span>
            </div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from "vue";
import api from "@/services/api";
import Icon from "@/components/Icon.vue";
import UiButton from "@/components/UiButton.vue";
import { A, useInv } from "./useInv";

defineEmits(["back"]);
const { L, fmt, signed, monthName, dateStr, period, flagText } = useInv();

const loading = ref(true);
const err = ref("");
const d = ref(null);
const busy = ref(false);
const msg = ref("");
const msgBad = ref(false);
const books = ref(null);
const snap = reactive({ date: "", stock_usd: null, source: "" });

const readyMonths = computed(() => (d.value?.months || []).filter((m) => m.ready));
const tot = computed(() => {
  const t = { sales: 0, shipping: 0, cogs: 0, courier: 0, ads: 0, profit: 0 };
  for (const m of readyMonths.value) for (const k of Object.keys(t)) t[k] += m[k];
  return t;
});
const KPIS = [
  { k: "sales", t: () => L("Net sales", "صافي المبيعات", "Ventes nettes"), v: () => tot.value.sales },
  { k: "shipping", t: () => L("+ Shipping charged", "+ الشحن المحصّل", "+ Livraison"), v: () => tot.value.shipping },
  { k: "cogs", t: () => L("− Cost of goods", "− تكلفة البضاعة", "− Coût"), v: () => tot.value.cogs },
  { k: "costs", t: () => L("− Cathedis + advertising", "− Cathedis + الإعلانات", "− Cathedis + pub"), v: () => tot.value.courier + tot.value.ads },
  { k: "profit", t: () => L("= Venture profit", "= ربح المشروع", "= Bénéfice"), v: () => tot.value.profit },
];
const maxAbs = computed(() => Math.max(1, ...(d.value?.months || []).map((m) => Math.abs(m.profit))));
const barH = (v) => `${Math.max(2, Math.round((Math.abs(v) / maxAbs.value) * 110))}px`;
const acc = (k) => (d.value?.accounts?.[k]?.prefixes || []).join(" + ");

async function load() {
  loading.value = true; err.value = "";
  try { d.value = await api.call(`${A}.venture_profit`, {}, { fresh: true }); }
  catch (e) { err.value = e?.message || String(e); }
  finally { loading.value = false; }
}

async function loadBooks() {
  books.value = null;
  if (!snap.date) return;
  try { books.value = await api.call(`${A}.stock_in_books`, { date: snap.date }, { fresh: true }); } catch { books.value = null; }
}

async function saveSnap() {
  busy.value = true; msg.value = "";
  try {
    const s = await api.call(`${A}.set_stock_snapshot`, { date: snap.date, stock_usd: snap.stock_usd, source: snap.source });
    d.value.stock = s; msgBad.value = false; msg.value = L("Saved.", "اتحفظ.", "Enregistré.");
    snap.date = ""; snap.stock_usd = null; snap.source = ""; books.value = null;
  } catch (e) { msgBad.value = true; msg.value = e?.message || String(e); }
  finally { busy.value = false; }
}

async function removeSnap(s) {
  if (!window.confirm(L("Remove this count? Shares for the months after it are worked out on the previous count.", "تحذف الجرد دا؟ النسب في الشهور اللي بعده هتتحسب على الجرد اللي قبله.", "Supprimer cet inventaire ?"))) return;
  busy.value = true; msg.value = "";
  try { d.value.stock = await api.call(`${A}.set_stock_snapshot`, { date: s.date, remove: 1 }); }
  catch (e) { msgBad.value = true; msg.value = e?.message || String(e); }
  finally { busy.value = false; }
}

onMounted(load);
</script>
