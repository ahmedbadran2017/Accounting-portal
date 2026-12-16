<template>
  <InvestorPage v-if="inv" :account="inv" @back="go({})" @venture="go({ view: 'venture' })" />
  <VenturePage v-else-if="view === 'venture'" @back="go({})" />
  <div v-else class="space-y-3.5">
    <div class="flex items-end gap-3 flex-wrap">
      <div class="min-w-0 text-small text-ink-3">
        {{ L("Investors' money in the goods, their share of the profit, and what was paid to them — straight from the books.",
             "فلوس المستثمرين في البضاعة، نصيبهم من الربح، واللي اتصرف لهم — من الدفاتر مباشرة.",
             "L'argent des investisseurs dans la marchandise, leur part du bénéfice et ce qui leur a été versé.") }}
      </div>
      <div class="flex-1"></div>
      <UiButton variant="secondary" size="sm" icon="chart" @click="go({ view: 'venture' })">
        {{ L("Venture profit by month", "ربح المشروع شهر بشهر", "Bénéfice par mois") }}
      </UiButton>
    </div>

    <div v-if="loading" class="py-16 text-center text-small text-ink-muted">{{ L("Loading…", "جاري التحميل…", "Chargement…") }}</div>
    <div v-else-if="err" class="py-16 text-center text-small text-tone-bad">
      {{ L("Load failed", "التحميل فشل", "Échec du chargement") }} — {{ err }}
    </div>

    <template v-else-if="d">
      <!-- the four numbers -->
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div class="rounded-card px-4 py-3.5 bg-ink text-white">
          <div class="text-micro text-white/70">{{ L("Capital standing", "رأس المال القائم", "Capital en place") }}</div>
          <div class="text-display font-extrabold tnum mt-1" dir="ltr">{{ fmt(d.totals.capital_usd) }} <span class="text-small text-white/60">USD</span></div>
          <div class="text-micro text-white/70 mt-1 flex flex-wrap gap-x-2">
            <span v-for="(v, c) in d.totals.capital_by_currency" :key="c" class="tnum" dir="ltr">{{ fmt(v) }} {{ c }}</span>
            <span>· {{ d.investors.length }} {{ L("investors", "مستثمرين", "investisseurs") }}</span>
          </div>
        </div>
        <div class="rounded-card px-4 py-3.5 bg-white border border-line shadow-card">
          <div class="text-micro text-ink-3">{{ L("Paid to them", "اتصرف لهم", "Versé") }}</div>
          <div class="text-display font-extrabold tnum mt-1" dir="ltr">{{ fmt(d.totals.drawn_usd) }} <span class="text-small text-ink-muted">USD</span></div>
          <div class="text-micro text-ink-3 mt-1">{{ L("since each one's start", "من بداية حساب كل واحد", "depuis le début de chacun") }}</div>
        </div>
        <div class="rounded-card px-4 py-3.5 bg-white border border-line shadow-card">
          <div class="text-micro text-ink-3">{{ L("Owed to them", "مستحق لهم", "Dû") }}</div>
          <template v-if="d.totals.any_closed">
            <div class="text-display font-extrabold tnum mt-1" :class="d.totals.balance_closed < 0 ? 'text-tone-bad' : ''" dir="ltr">{{ signed(d.totals.balance_closed) }} <span class="text-small text-ink-muted">USD</span></div>
            <div class="text-micro text-ink-3 mt-1">{{ L("closed cycles less what was paid", "الدورات المقفولة ناقص اللي اتصرف", "cycles clôturés moins versé") }}</div>
          </template>
          <template v-else>
            <div class="text-lead font-bold text-tone-warn mt-2">{{ L("After the first close", "بعد أول إقفال", "Après la première clôture") }}</div>
            <div class="text-micro text-ink-3 mt-1">{{ L("no cycle has been closed yet", "مفيش دورة اتقفلت لسه", "aucun cycle clôturé") }}</div>
          </template>
        </div>
        <button type="button" class="text-start rounded-card px-4 py-3.5 bg-white border border-line shadow-card hover:border-ink-muted" @click="go({ view: 'venture' })">
          <div class="text-micro text-ink-3">{{ L("Venture profit", "ربح المشروع", "Bénéfice") }} {{ d.venture_year.year }}</div>
          <div class="text-display font-extrabold tnum mt-1" :class="d.venture_year.profit < 0 ? 'text-tone-bad' : ''" dir="ltr">{{ signed(d.venture_year.profit) }} <span class="text-small text-ink-muted">USD</span></div>
          <div class="text-micro text-ink-3 mt-1">
            <template v-if="d.venture_year.months.length">{{ period(d.venture_year.months[0], d.venture_year.months[d.venture_year.months.length - 1]) }} · {{ L("finished months", "الشهور الجاهزة", "mois complets") }}</template>
            <template v-else>{{ L("no finished month yet", "مفيش شهر جاهز", "aucun mois complet") }}</template>
          </div>
        </button>
      </div>

      <!-- what to sort out before closing anything -->
      <div v-if="d.alerts.length" class="rounded-card px-4 py-3 border border-tone-warnline bg-tone-warnbg">
        <div class="text-lead font-bold text-tone-warn">{{ L("Before you close a cycle", "قبل ما تقفل دورة", "Avant de clôturer") }}</div>
        <ul class="mt-1.5 grid md:grid-cols-2 gap-x-6 gap-y-1 text-small text-ink-2">
          <li v-for="(a, i) in d.alerts" :key="i" class="flex gap-1.5"><span class="text-tone-warn">•</span><span>
            <template v-if="a.kind === 'courier_missing'">{{ L("Cathedis bill for", "فاتورة Cathedis لشهر", "Facture Cathedis de") }} {{ monthName(a.month) }} {{ L("is not booked — that month's profit is overstated.", "مش متسجلة — ربح الشهر طالع أعلى من الحقيقة.", "non comptabilisée — bénéfice surévalué.") }}</template>
            <template v-else-if="a.kind === 'ads_low'">{{ L("Advertising for", "إعلانات", "Publicité de") }} {{ monthName(a.month) }}: <span class="tnum" dir="ltr">{{ fmt(a.ads) }} USD</span> {{ L("only — bills look missing.", "بس — شكلها ناقصة فواتير.", "seulement — factures manquantes ?") }}</template>
            <template v-else-if="a.kind === 'terms_unset'">{{ L("No terms recorded for", "مفيش شروط متسجلة لـ", "Pas de conditions pour") }} {{ a.names.join(L(", ", "، ", ", ")) }} — {{ L("the defaults are used (Mudaraba 50%, quarterly).", "شغالين على الافتراضي (مضاربة 50%، كل 3 شهور).", "valeurs par défaut (moudaraba 50 %, trimestriel).") }}</template>
            <template v-else-if="a.kind === 'suspect_move'">{{ a.name }}: {{ L("two capital movements of", "حركتين رأس مال بنفس المبلغ", "deux mouvements de") }} <span class="tnum" dir="ltr">{{ signed(a.amount) }} {{ a.currency }}</span> {{ L("days apart, one with no description", "ورا بعض، واحدة من غير بيان", "à quelques jours, l'un sans libellé") }} ({{ a.a }} · {{ a.b }}) — {{ L("check it is not a duplicate.", "اتأكد إنها مش مكررة.", "vérifier le doublon.") }}</template>
            <template v-else-if="a.kind === 'agreement_end'"><template v-for="(x, k) in a.items" :key="x.account">{{ k ? L("; ", "؛ ", " ; ") : "" }}{{ x.name }}: {{ x.ended ? L("agreement ended in", "الاتفاق انتهى في", "accord terminé en") : L("agreement ends in", "الاتفاق بينتهي في", "accord se termine en") }} {{ monthName(x.end.slice(0, 7)) }} — {{ L("capital to return", "رأس مال يترد", "capital à rendre") }} <span class="tnum" dir="ltr">{{ fmt(x.capital) }} {{ x.currency }}</span></template></template>
            <template v-else-if="a.kind === 'stock_old'">{{ L("The last stock count is from", "آخر جرد للمخزون من", "Dernier inventaire :") }} {{ dateStr(a.date) }} — {{ L("shares are struck on it until a new one is recorded.", "النسب بتتحسب عليه لحد ما يتسجل جرد جديد.", "les parts en dépendent jusqu'au prochain.") }}</template>
          </span></li>
        </ul>
      </div>

      <!-- everybody -->
      <div class="bg-white border border-line rounded-card shadow-card overflow-hidden">
        <div class="px-4 py-3 border-b border-line-hair flex items-center gap-2 flex-wrap">
          <span class="text-lead font-bold">{{ L("All investors", "كل المستثمرين", "Tous les investisseurs") }}</span>
          <span class="text-micro text-ink-3">{{ L("capital in the currency it was agreed in", "رأس المال بعملة الاتفاق", "capital dans la devise convenue") }}</span>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-base2">
            <thead><tr class="bg-app-warm2 text-micro font-bold text-ink-3 whitespace-nowrap">
              <th class="px-4 py-2 text-start">{{ L("Investor", "المستثمر", "Investisseur") }}</th>
              <th class="px-3 py-2 text-start">{{ L("Counted from", "الحساب من", "Compté depuis") }}</th>
              <th class="px-3 py-2 text-end">{{ L("Capital", "رأس المال", "Capital") }}</th>
              <th class="px-3 py-2 text-end">{{ L("Paid", "اتصرف له", "Versé") }}</th>
              <th class="px-3 py-2 text-start">{{ L("Terms", "الشروط", "Conditions") }}</th>
              <th class="px-3 py-2 text-start">{{ L("Last cycle", "آخر دورة", "Dernier cycle") }}</th>
              <th class="px-3 py-2"></th>
            </tr></thead>
            <tbody>
              <tr v-for="i in d.investors" :key="i.account" class="border-t border-line-hair hover:bg-app-warm2 cursor-pointer" @click="go({ inv: i.account })">
                <td class="px-4 py-2.5">
                  <div class="font-bold">{{ i.name }}</div>
                  <div class="text-micro text-ink-3">{{ i.company }}<template v-if="i.capital_out"> · {{ L("returned", "رجع له", "rendu") }} <span class="tnum" dir="ltr">{{ fmt(i.capital_out) }}</span> {{ L("of", "من", "sur") }} <span class="tnum" dir="ltr">{{ fmt(i.capital_in) }}</span></template></div>
                </td>
                <td class="px-3 py-2.5 text-ink-2">{{ monthName((i.start || i.first_date || '').slice(0, 7)) }}
                  <div v-if="i.end" class="text-micro" :class="i.ended ? 'text-tone-warn font-semibold' : 'text-ink-3'">{{ i.ended ? L("ended", "انتهى", "terminé") : L("until", "لحد", "jusqu'à") }} {{ monthName(i.end.slice(0, 7)) }}</div></td>
                <td class="px-3 py-2.5 text-end">
                  <div class="font-bold tnum" dir="ltr">{{ fmt(i.capital) }} <span class="text-micro text-ink-3">{{ i.currency }}</span></div>
                  <div v-if="i.currency !== 'USD'" class="text-micro text-ink-3 tnum" dir="ltr">≈ {{ fmt(i.capital_usd) }} USD</div>
                </td>
                <td class="px-3 py-2.5 text-end tnum" dir="ltr">{{ i.drawn_usd ? fmt(i.drawn_usd) : "—" }}</td>
                <td class="px-3 py-2.5">
                  <span v-if="i.terms_set" class="text-micro font-bold px-2 py-0.5 rounded-full bg-tone-goodbg text-tone-good">
                    {{ i.deal === 'loan' ? L("loan", "قرض", "prêt") : L("Mudaraba", "مضاربة", "Moudaraba") }} · {{ i.cycle_months }} {{ L("mo", "شهور", "mois") }}
                  </span>
                  <span v-else class="text-micro font-bold px-2 py-0.5 rounded-full bg-tone-warnbg text-tone-warn">{{ L("defaults", "افتراضي", "par défaut") }}</span>
                </td>
                <td class="px-3 py-2.5">
                  <template v-if="i.last_cycle">
                    <div class="text-small">{{ period(i.last_cycle.from, i.last_cycle.to) }}</div>
                    <span class="text-micro font-bold px-1.5 py-0.5 rounded-full" :class="statusClass(i.last_cycle.status)">{{ statusText(i.last_cycle.status) }}</span>
                  </template>
                  <span v-else class="text-small text-ink-3">{{ L("first cycle still running", "أول دورة لسه شغالة", "premier cycle en cours") }}</span>
                </td>
                <td class="px-3 py-2.5 text-end"><Icon name="chev" :size="14" class="rtl:rotate-180" color="#a8a29e" /></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="text-micro text-ink-3 leading-relaxed">
        {{ L("How it is worked out: venture profit = net sales + shipping − cost of goods − Cathedis − advertising, from January 2026. Each month an investor's slice is his capital (weighted by the days it was in) ÷ the counted stock; he takes his agreed part (half under the standard deal) of his slice's profit. 2025 is settled outside this screen: its books were never corrected.",
             "الحسبة: ربح المشروع = صافي المبيعات + الشحن − تكلفة البضاعة − Cathedis − الإعلانات، من يناير 2026. كل شهر حصة المستثمر = فلوسه (حسب الأيام اللي كانت شغالة فيها) ÷ المخزون المجرود، وليه نسبته المتفق عليها (النص في الاتفاق العادي) من ربح حصته. 2025 بيتسوّى برا الصفحة دي لأن دفاترها ما اتصححتش.",
             "Calcul : bénéfice = ventes nettes + livraison − coût des marchandises − Cathedis − publicité, depuis janvier 2026. Part mensuelle = capital (pondéré par jours) ÷ stock compté ; l'investisseur reçoit sa part convenue (la moitié dans l'accord standard). 2025 est réglé hors de cet écran.") }}
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import api from "@/services/api";
import UiButton from "@/components/UiButton.vue";
import Icon from "@/components/Icon.vue";
import InvestorPage from "@/pages/reports/investors/InvestorPage.vue";
import VenturePage from "@/pages/reports/investors/VenturePage.vue";
import { A, useInv } from "@/pages/reports/investors/useInv";

const { L, fmt, signed, monthName, dateStr, period, statusText, statusClass } = useInv();
const route = useRoute();
const router = useRouter();
const inv = computed(() => route.query.inv || "");
const view = computed(() => route.query.view || "");

const loading = ref(true);
const err = ref("");
const d = ref(null);

function go(q) { router.push({ query: q }); }

async function load() {
  loading.value = true; err.value = "";
  try { d.value = await api.call(`${A}.investor_list`, {}, { fresh: true }); }
  catch (e) { err.value = e?.message || String(e); d.value = null; }
  finally { loading.value = false; }
}

watch(() => [inv.value, view.value], ([i, v]) => { if (!i && !v) load(); });
onMounted(() => { if (!inv.value && !view.value) load(); });
</script>
