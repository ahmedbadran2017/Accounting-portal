<template>
  <div class="sk" :class="{ phone: isPhone }">
    <!-- head: what this is + the period -->
    <div class="sk-head">
      <div>
        <h2>Souk · Jcuisine</h2>
        <p class="sk-note">{{ L("منتجات بنشتريها من أسواق المغرب وبنبيعها تحت براند Jcuisine", "Products bought in Morocco's markets, sold under the Jcuisine brand") }}<template v-if="D.launch"> · {{ L("من", "since") }} <span dir="ltr">{{ dm(D.launch) }}</span></template></p>
      </div>
      <div class="sk-periods" role="tablist" :aria-label="L('الفترة', 'Period')">
        <button v-for="pr in PERIODS" :key="pr.k" type="button" role="tab" :aria-selected="period === pr.k" :class="{ on: period === pr.k }" @click="pick(pr.k)">{{ pr.label() }}</button>
      </div>
    </div>

    <div v-if="err && !D.head" class="sk-error">
      <b>{{ L("الأرقام ما اتحملتش", "The numbers did not load") }}</b><span>{{ err }}</span>
      <button type="button" class="sk-btn" @click="reload(true)">{{ L("حاول تاني", "Try again") }}</button>
    </div>
    <div v-else-if="!D.head && loading" class="sk-skel"><div></div><div></div><div></div></div>
    <div v-else-if="D.empty" class="sk-panel sk-muted">{{ L("لسه مفيش منتجات Souk على المتجر.", "No Souk product is live yet.") }}</div>

    <template v-else-if="D.head">
      <!-- ── hero: sales first (the strategy is value, not order count) ── -->
      <div class="sk-top" :class="{ dim: loading }">
        <div class="sk-hero">
          <div class="sk-hero-glow" aria-hidden="true"></div>
          <div class="sk-hero-top">
            <span>{{ L("مبيعات Souk", "Souk sales") }} · <span dir="ltr">{{ rangeLabel }}</span></span>
            <span v-if="D.live" class="sk-live"><i aria-hidden="true"></i>{{ L("مباشر", "Live") }}</span>
          </div>
          <div class="sk-hero-num" dir="ltr">{{ money(H.sales) }} <small>{{ MAD }}</small></div>
          <div class="sk-hero-sub">
            <span v-if="H.share != null">{{ L("من مبيعات المغرب", "of Morocco's sales") }} <b dir="ltr">{{ H.share }}%</b></span>
            <span>{{ L("ربح إجمالي", "Gross margin") }} <b dir="ltr">{{ H.margin == null ? "—" : H.margin + "%" }}</b></span>
          </div>
          <table class="sk-cmp">
            <thead><tr><th></th><th>{{ L("دلوقتي", "Now") }}</th><th v-if="PV">{{ prevHead }}</th></tr></thead>
            <tbody>
              <tr v-for="r in cmpRows" :key="r.k" :class="{ lead: r.k === 'sales' }">
                <td>{{ r.label }}</td>
                <td dir="ltr"><b>{{ r.now }}</b></td>
                <td v-if="PV" dir="ltr"><span>{{ r.prev }}</span><em v-if="r.pct != null" class="sk-chip" :class="r.pct >= 0 ? 'up' : 'down'">{{ arrow(r.pct) }}</em></td>
              </tr>
            </tbody>
          </table>
          <div class="sk-hero-foot">
            <span>{{ L("طلبات فيها منتج Souk", "Orders with a Souk product") }} <b dir="ltr">{{ n(H.orders) }}</b></span>
            <span v-if="H.gone">{{ L("ملغي/مكرر", "Cancelled/duplicate") }} <b dir="ltr">{{ n(H.gone) }}</b></span>
            <span>{{ L("قطع", "Units") }} <b dir="ltr">{{ n(H.units) }}</b></span>
          </div>
        </div>

        <!-- four decision cards -->
        <div class="sk-cards">
          <article class="sk-card">
            <div class="sk-card-top">{{ L("الربح الإجمالي", "Gross profit") }}<span class="sk-tag" :class="marginTone(H.margin)">{{ H.margin == null ? "—" : H.margin + "%" }}</span></div>
            <div class="sk-card-num" dir="ltr">{{ money(H.profit) }} <small>{{ MAD }}</small></div>
            <div class="sk-card-note">{{ L("على كل الطلبات الحقيقية", "On all real orders") }} (<b dir="ltr">{{ n(H.real) }}</b>){{ L("، حتى اللي لسه في الطريق: المبيعات (بالسعر اللي الزبون دفعه) ناقص تكلفة الشراء — قبل المرتجعات وتكلفة التوصيل والإعلانات", ", including those still on the way: sales (the price the customer paid) minus the purchase cost — before returns, courier cost and ads") }}</div>
          </article>
          <article class="sk-card">
            <div class="sk-card-top">{{ L("بعد التوصيل", "After delivery") }}<span class="sk-tag" :class="(DL.after_delivery || 0) >= 0 ? 'good' : 'bad'">{{ n(DL.delivered) }} {{ L("اتسلّم", "delivered") }}</span></div>
            <div class="sk-card-num" dir="ltr">{{ DL.after_delivery == null ? "—" : money(DL.after_delivery) }} <small>{{ MAD }}</small></div>
            <div class="sk-card-note">{{ L("على الطلبات اللي خلصت بس (اتسلّمت أو رجعت):", "Only on finished parcels (delivered or returned):") }}</div>
            <ul v-if="DL.gross_delivered != null" class="sk-bridge">
              <li><span>{{ L("ربح اللي اتسلّم", "Profit of delivered") }} (<b dir="ltr">{{ n(DL.delivered) }}</b>)</span><b dir="ltr">{{ money(DL.gross_delivered) }}</b></li>
              <li><span>+ {{ L("رسوم توصيل من الزبون", "Delivery fees paid") }}<em v-if="DL.free_shipping"> · {{ n(DL.free_shipping) }} {{ L("طلب شحنه مجاني", "shipped free") }}</em></span><b dir="ltr">{{ money(DL.fees_net) }}</b></li>
              <li v-if="DL.courier_rate"><span>− Cathedis <b dir="ltr">{{ n(DL.parcels) }}</b> {{ L("طرد ×", "parcels ×") }} <b dir="ltr">{{ DL.courier_rate }}</b> <em>({{ L("فاتورة", "bill of") }} {{ monthName(DL.courier_month) }})</em></span><b dir="ltr">−{{ money(DL.courier_cost) }}</b></li>
              <li v-if="DL.open" class="sk-bridge-open"><span>{{ L("مش محسوب لسه:", "Not counted yet:") }} <b dir="ltr">{{ n(DL.open) }}</b> {{ L("طلب في الطريق، ربحهم", "orders on the way, profit") }}</span><b dir="ltr">{{ money(DL.open_profit) }}</b></li>
            </ul>
          </article>
          <article class="sk-card">
            <div class="sk-card-top">{{ L("نسبة التسليم", "Delivery rate") }}<span class="sk-tag" :class="DL.rate == null ? 'flat' : DL.rate >= 80 ? 'good' : 'bad'">{{ n(DL.returned) }} {{ L("رجع", "returned") }}</span></div>
            <div class="sk-card-num" dir="ltr">{{ DL.rate == null ? "—" : DL.rate + "%" }}</div>
            <div class="sk-card-note">{{ L("في الطريق", "On the way") }} <b dir="ltr">{{ n(DL.moving) }}</b> · {{ L("لسه ما اتشحنش", "Not shipped yet") }} <b dir="ltr">{{ n(DL.waiting) }}</b></div>
          </article>
          <article class="sk-card">
            <div class="sk-card-top">{{ L("زيارات متجر Jcuisine", "Jcuisine store visits") }}<span class="sk-tag flat">{{ F.cvr == null ? "—" : F.cvr + "%" }}</span></div>
            <div class="sk-card-num" dir="ltr">{{ F.views == null ? "—" : n(F.views) }}</div>
            <div v-if="F.views == null" class="sk-card-note">{{ L("أرقام Shopify بتوصل متأخرة يوم، فالفترة دي لسه ما وصلتش — شوف آخر 7 أيام", "Shopify's figures arrive a day late, so this period is not in yet — see the last 7 days") }}</div>
            <div v-else class="sk-card-note">{{ L("طلبات من المتجر", "Store orders") }} <b dir="ltr">{{ n(F.orders) }}</b> · {{ L("نسبة التحويل = الطلبات ÷ الزيارات (Shopify، متأخرة يوم)", "Conversion = orders ÷ visits (Shopify, a day behind)") }}</div>
          </article>
        </div>
      </div>

      <!-- ── growth since launch ── -->
      <section class="sk-panel">
        <div class="sk-panel-head">
          <h3>{{ L("النمو من أول يوم", "Growth since day one") }}</h3>
          <div class="sk-seg" role="group" :aria-label="L('المؤشر', 'Metric')">
            <button v-for="m in METRICS" :key="m.k" type="button" :class="{ on: metric === m.k }" @click="metric = m.k; save('jp_souk_metric', m.k)">{{ m.label() }}</button>
          </div>
        </div>
        <div ref="chartWrap" class="sk-chart-wrap" dir="ltr">
          <div class="sk-chart" :style="{ gridTemplateColumns: `repeat(${bars.length}, minmax(${isPhone ? 9 : 14}px, 1fr))` }">
            <div v-for="b in bars" :key="b.d" class="sk-col" :title="b.tip">
              <span class="sk-col-v">{{ b.label }}</span>
              <div class="sk-col-bar" :class="{ today: b.today, neg: b.neg }" :style="{ height: b.h }"></div>
              <span class="sk-col-d">{{ b.d.slice(8) }}</span>
            </div>
          </div>
        </div>
        <div class="sk-legend">
          <span>{{ METRIC_NOTE[metric]() }}</span>
          <span><i class="sq today"></i>{{ L("النهارده — لسه بيتحسب", "Today — still running") }}</span>
        </div>
      </section>

      <!-- ── products: where the decisions are ── -->
      <section class="sk-panel">
        <div class="sk-panel-head">
          <h3>{{ L("المنتجات", "Products") }} <small>{{ L("المبيعات والهامش من أول يوم · المباع في الفترة", "Sales and margin since day one · sold in the period") }}</small></h3>
          <div class="sk-seg" role="group" :aria-label="L('فلتر', 'Filter')">
            <button v-for="f in FILTERS" :key="f.k" type="button" :class="{ on: filter === f.k }" @click="filter = f.k">{{ f.label() }} <b dir="ltr">{{ f.k === 'all' ? liveProducts.length : flagCount(f.k) }}</b></button>
          </div>
        </div>
        <div v-if="!shownProducts.length" class="sk-muted">{{ L("مفيش منتجات هنا.", "Nothing here.") }}</div>
        <div v-else-if="!isPhone" class="sk-table-wrap">
          <table class="sk-table">
            <thead>
              <tr>
                <th>{{ L("المنتج", "Product") }}</th>
                <th class="e">{{ L("اتباع في الفترة", "Sold (period)") }}</th>
                <th class="e">{{ L("سعر البيع", "Price") }}</th>
                <th class="e">{{ L("التكلفة", "Cost") }}</th>
                <th class="e">{{ L("الهامش", "Margin") }}</th>
                <th class="e">{{ L("اتباع كله", "Sold total") }}</th>
                <th class="e">{{ L("التسليم", "Delivered") }}</th>
                <th class="e">{{ L("المخزون", "Stock") }}</th>
                <th>{{ L("القرار", "Call") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in shownProducts" :key="p.sku">
                <td class="sk-prod"><b dir="ltr">{{ p.sku }}</b><span :title="p.title">{{ p.title }}</span></td>
                <td class="e" dir="ltr"><b>{{ n(p.sold_period) }}</b><small v-if="p.sales_period">{{ money(p.sales_period) }}</small></td>
                <td class="e" dir="ltr">{{ p.price == null ? "—" : plain(p.price) }}</td>
                <td class="e" dir="ltr">{{ p.unit_cost == null ? "—" : plain(p.unit_cost) }}</td>
                <td class="e" dir="ltr"><span class="sk-tag" :class="marginTone(p.margin)">{{ p.margin == null ? "—" : p.margin + "%" }}</span></td>
                <td class="e" dir="ltr">{{ n(p.sold) }}<small v-if="p.sales">{{ money(p.sales) }}</small></td>
                <td class="e" dir="ltr">{{ p.delivery_rate == null ? "—" : p.delivery_rate + "%" }}</td>
                <td class="e" dir="ltr">{{ n(p.stock) }}<small v-if="p.days_left != null" :class="{ warn: p.days_left < D.thresholds.stock_days }">{{ L("يكفي", "lasts") }} {{ p.days_left }} {{ L("يوم", "d") }}</small></td>
                <td><span v-for="f in p.flags" :key="f" class="sk-flag" :class="f">{{ FLAG[f]() }}</span><span v-if="!p.flags.length" class="sk-muted">—</span></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="sk-plist">
          <div v-for="p in shownProducts" :key="p.sku" class="sk-pcard">
            <div class="sk-pcard-top"><b dir="ltr">{{ p.sku }}</b><span class="sk-tag" :class="marginTone(p.margin)">{{ p.margin == null ? "—" : p.margin + "%" }}</span></div>
            <div class="sk-pcard-title">{{ p.title }}</div>
            <div class="sk-pcard-nums">
              <span>{{ L("الفترة", "Period") }} <b dir="ltr">{{ n(p.sold_period) }}</b></span>
              <span>{{ L("سعر/تكلفة", "Price/cost") }} <b dir="ltr">{{ p.price == null ? "—" : plain(p.price) }}/{{ p.unit_cost == null ? "—" : plain(p.unit_cost) }}</b></span>
              <span>{{ L("مخزون", "Stock") }} <b dir="ltr">{{ n(p.stock) }}</b><template v-if="p.days_left != null"> · <span dir="ltr">{{ p.days_left }}</span>{{ L("ي", "d") }}</template></span>
            </div>
            <div v-if="p.flags.length"><span v-for="f in p.flags" :key="f" class="sk-flag" :class="f">{{ FLAG[f]() }}</span></div>
          </div>
        </div>
        <div class="sk-legend">
          <span><i class="sk-flag low_margin">{{ FLAG.low_margin() }}</i> {{ L("هامش أقل من", "margin under") }} <span dir="ltr">{{ D.thresholds.low_margin }}%</span> {{ L("قبل التوصيل والإعلان", "before delivery and ads") }}</span>
          <span><i class="sk-flag restock">{{ FLAG.restock() }}</i> {{ L("المخزون يخلص في أقل من", "stock runs out in under") }} <span dir="ltr">{{ D.thresholds.stock_days }}</span> {{ L("أيام بسرعة الأسبوع اللي فات", "days at last week's pace") }}</span>
          <span><i class="sk-flag scale">{{ FLAG.scale() }}</i> {{ L("هامش", "margin") }} <span dir="ltr">{{ D.thresholds.scale_margin }}%+</span> {{ L("وبيتسلّم كويس", "and delivers well") }}</span>
          <span><i class="sk-flag no_sales">{{ FLAG.no_sales() }}</i> {{ L("على المتجر أسبوع ومش بيتباع", "live a week, not selling") }}</span>
        </div>
      </section>

      <!-- ── the supply side ── -->
      <section class="sk-two">
        <div class="sk-panel">
          <div class="sk-panel-head"><h3>{{ L("المنتجات في السكة", "The product pipeline") }}</h3></div>
          <div class="sk-steps">
            <div v-for="s in stages" :key="s.k" class="sk-step" :class="{ on: s.n, live: s.k === 'live', drop: s.k === 'dropped' }">
              <b dir="ltr">{{ n(s.n) }}</b><span>{{ s.label }}</span>
            </div>
          </div>
          <div class="sk-pick">
            <span>{{ L("اقتراحات من الأسواق", "Picks from the markets") }} <b dir="ltr">{{ n(PL.picks.new) }}</b></span>
            <span>{{ L("مهتمين بيها", "Interested") }} <b dir="ltr">{{ n(PL.picks.interested) }}</b></span>
            <span v-if="PL.picks.approved">{{ L("اتوافق عليها", "Approved") }} <b dir="ltr">{{ n(PL.picks.approved) }}</b></span>
            <span v-if="PL.picks.bought">{{ L("اتشرت", "Bought") }} <b dir="ltr">{{ n(PL.picks.bought) }}</b></span>
          </div>
        </div>
        <div class="sk-panel">
          <div class="sk-panel-head"><h3>{{ L("فلوس في المخزون", "Cash in stock") }}</h3></div>
          <div class="sk-card-num" dir="ltr">{{ money(PL.stock_value) }} <small>{{ MAD }}</small></div>
          <div class="sk-note">{{ n(PL.stock_units) }} {{ L("قطعة في المخزن بسعر الشراء", "units in the warehouse at cost") }} · {{ L("اتصرف على الشراء من الأول", "spent on buying since day one") }} <b dir="ltr">{{ money(spent) }}</b> {{ MAD }}</div>
        </div>
      </section>

      <p class="sk-foot">
        {{ L("المبيعات بالدرهم شاملة الضريبة ومن غير رسوم التوصيل · الربح = المبيعات − متوسط تكلفة الشراء من إيصالات الاستلام (من غير خصم الضريبة: الـTVA اللي بتتدفع فعلًا قليلة جدًا) · الإعلانات مش محسوبة لسه لأن صرف Meta مش متسجّل لكل براند", "MAD, VAT included, delivery fee out · profit = sales − the average receipt cost (VAT not taken off: the TVA actually paid is very small) · ads are not in yet: Meta spend is not booked per brand") }}
        <span v-if="D.generated_at"> · {{ L("محدّث", "Updated") }} <span dir="ltr">{{ D.generated_at.slice(11) }}</span></span>
      </p>
    </template>
  </div>
</template>

<script setup>
// Souk · Jcuisine — the partners' tab for the Morocco local-sourcing line
// (api/partners_souk.py). Lives inside Partners.vue and shares its look through
// the CSS variables set on `.jp`; bilingual on its own like its parent.
import { ref, computed, onMounted, watch, nextTick } from "vue";
import api from "@/services/api";

const props = defineProps({ lang: { type: String, default: "ar" }, isPhone: { type: Boolean, default: false } });
const L = (ar, en) => (props.lang === "ar" ? ar : en);
const MAD = computed(() => L("د.م", "MAD"));

function stored(k, d) { try { return localStorage.getItem(k) || d; } catch { return d; } }
function save(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } }

const PERIODS = [
  { k: "today", label: () => L("النهارده", "Today") },
  { k: "yesterday", label: () => L("إمبارح", "Yesterday") },
  { k: "7d", label: () => L("آخر 7 أيام", "Last 7 days") },
  { k: "30d", label: () => L("آخر 30 يوم", "Last 30 days") },
  { k: "month", label: () => L("الشهر ده", "This month") },
  { k: "launch", label: () => L("من البداية", "Since launch") },
];
const PREV_HEAD = {
  today: () => L("الأسبوع اللي فات نفس الساعة", "Last week, same hour"), yesterday: () => L("نفس اليوم الأسبوع اللي فات", "Same day last week"),
  "7d": () => L("الـ 7 أيام اللي قبلها", "7 days before"), "30d": () => L("الـ 30 يوم اللي قبلها", "30 days before"),
  month: () => L("نفس الأيام الشهر اللي فات", "Same days last month"),
};
const period = ref(stored("jp_souk_period", "7d"));
const data = ref(null), loading = ref(false), err = ref("");
const D = computed(() => data.value || {});
const H = computed(() => D.value.head || {});
const PV = computed(() => D.value.prev || null);
const DL = computed(() => D.value.delivery || {});
const F = computed(() => D.value.funnel || {});
const PL = computed(() => D.value.pipeline || { stages: {}, picks: {} });
const prevHead = computed(() => (PREV_HEAD[D.value.key] ? PREV_HEAD[D.value.key]() : ""));

async function reload(fresh = false) {
  if (loading.value) return;
  loading.value = true; err.value = "";
  try {
    const args = { period: period.value };
    if (fresh) args.fresh = 1;
    const res = await api.call("accounting_portal.api.partners_souk.get_souk", args, { fresh: true });
    if (res) data.value = res;
  } catch (e) {
    err.value = String((e && e.message) || e).slice(0, 180);
  } finally { loading.value = false; }
}
function pick(k) { if (k === period.value) return; period.value = k; save("jp_souk_period", k); reload(); }
defineExpose({ reload, loading });
onMounted(() => reload());

// ── formatting ──
const n = (v) => (v === null || v === undefined || v === "" ? "—" : Number(v).toLocaleString("en-US", { maximumFractionDigits: 0 }));
const plain = (v) => Number(v || 0).toLocaleString("en-US", { maximumFractionDigits: 1 });
function money(v) {
  if (v === null || v === undefined) return "—";
  const x = Number(v), a = Math.abs(x);
  if (props.isPhone && a >= 1e5) return (x / 1e3).toFixed(0) + "k";
  return x.toLocaleString("en-US", { maximumFractionDigits: 0 });
}
const arrow = (v) => (v > 0 ? "▲ " : v < 0 ? "▼ " : "") + Math.abs(v).toFixed(1) + "%";
const MONTHS = [["يناير", "Jan"], ["فبراير", "Feb"], ["مارس", "Mar"], ["أبريل", "Apr"], ["مايو", "May"], ["يونيو", "Jun"],
  ["يوليو", "Jul"], ["أغسطس", "Aug"], ["سبتمبر", "Sep"], ["أكتوبر", "Oct"], ["نوفمبر", "Nov"], ["ديسمبر", "Dec"]];
const monthName = (ym) => { const m = MONTHS[Number(String(ym || "").slice(5, 7)) - 1]; return m ? L(m[0], m[1]) : ym; };
const dm = (d) => (d ? d.slice(8) + "/" + d.slice(5, 7) : "");
const rangeLabel = computed(() => (D.value.from === D.value.to ? dm(D.value.from) : dm(D.value.from) + " – " + dm(D.value.to)));
const marginTone = (m) => (m == null ? "flat" : m < (D.value.thresholds || {}).low_margin ? "bad" : m >= (D.value.thresholds || {}).scale_margin ? "good" : "mid");

const cmpRows = computed(() => {
  const h = H.value, p = PV.value || {};
  return [
    { k: "sales", label: L("المبيعات", "Sales") + " " + MAD.value, now: n(h.sales), prev: n(p.sales), pct: p.pct_sales },
    { k: "orders", label: L("طلبات حقيقية", "Real orders"), now: n(h.real), prev: n(p.real), pct: p.pct_real },
    { k: "avg", label: L("متوسط Souk في الطلب", "Souk per order"), now: n(h.avg), prev: n(p.avg), pct: p.pct_avg },
    { k: "profit", label: L("ربح إجمالي", "Gross profit"), now: n(h.profit), prev: n(p.profit), pct: p.pct_profit },
  ];
});

// ── growth chart ──
const METRICS = [
  { k: "sales", label: () => L("المبيعات", "Sales") },
  { k: "orders", label: () => L("الطلبات", "Orders") },
  { k: "profit", label: () => L("الربح", "Profit") },
  { k: "share", label: () => L("من المغرب %", "Share %") },
  { k: "views", label: () => L("الزيارات", "Visits") },
];
const METRIC_NOTE = {
  sales: () => L("مبيعات Souk في اليوم (درهم، شاملة الضريبة)", "Souk sales per day (MAD, VAT included)"),
  orders: () => L("طلبات حقيقية فيها منتج Souk", "Real orders with a Souk product"),
  profit: () => L("الربح الإجمالي في اليوم، قبل التوصيل والإعلانات", "Gross profit per day, before delivery and ads"),
  share: () => L("نصيب Souk من مبيعات المغرب في اليوم", "Souk's share of Morocco's sales per day"),
  views: () => L("زيارات متجر Jcuisine على Shopify", "Jcuisine store visits on Shopify"),
};
const metric = ref(stored("jp_souk_metric", "sales"));
// the latest days matter most: when the chart is wider than the screen, open it at today
const chartWrap = ref(null);
watch(() => D.value.series, () => nextTick(() => { const el = chartWrap.value; if (el) el.scrollLeft = el.scrollWidth; }));
const bars = computed(() => {
  const s = D.value.series || [];
  const k = metric.value;
  const vals = s.map((x) => (x[k] == null ? null : Number(x[k])));
  const top = Math.max(1, ...vals.map((v) => Math.abs(v || 0)));
  const room = props.isPhone ? 140 : 170;
  return s.map((x, i) => {
    const v = vals[i];
    const label = v == null ? "" : k === "share" ? v.toFixed(0) + "%" : Math.abs(v) >= 1e4 ? (v / 1e3).toFixed(0) + "k" : Math.round(v).toLocaleString("en-US");
    return { d: x.d, label, today: x.d === D.value.today, neg: (v || 0) < 0,
             h: (v ? (Math.abs(v) / top) * room + 3 : 2) + "px", tip: x.d + " · " + (label || "—") };
  });
});

// ── products ──
const FLAG = {
  low_margin: () => L("هامش ضعيف", "Low margin"), restock: () => L("اشتري تاني", "Restock"),
  scale: () => L("زوّد الإعلان", "Scale up"), no_sales: () => L("مش بيتباع", "Not selling"),
};
const FILTERS = [
  { k: "all", label: () => L("الكل", "All") },
  { k: "low_margin", label: FLAG.low_margin }, { k: "restock", label: FLAG.restock },
  { k: "scale", label: FLAG.scale }, { k: "no_sales", label: FLAG.no_sales },
];
const filter = ref("all");
// products that never sold and are not on the shop yet belong to the pipeline, not the table
const liveProducts = computed(() => (D.value.products || []).filter((p) => p.sold || p.stage === "live"));
const flagCount = (f) => liveProducts.value.filter((p) => p.flags.includes(f)).length;
const shownProducts = computed(() => (filter.value === "all" ? liveProducts.value : liveProducts.value.filter((p) => p.flags.includes(filter.value))));
const spent = computed(() => (D.value.products || []).reduce((a, p) => a + Number(p.spent || 0), 0));

// ── pipeline ──
const STAGES = [
  ["buying", "بيتشري", "Buying"], ["bought", "اتشرى", "Bought"], ["photos", "تصوير", "Photos"], ["studio", "ستوديو", "Studio"],
  ["content", "محتوى", "Content"], ["review", "مراجعة", "Review"], ["live", "على المتجر", "Live"], ["dropped", "اتلغى", "Dropped"],
];
const stages = computed(() => STAGES.map(([k, ar, en]) => ({ k, label: L(ar, en), n: (PL.value.stages || {})[k] || 0 })));
</script>

<style scoped>
.sk { display: flex; flex-direction: column; gap: 16px; }
.sk-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.sk-head h2 { margin: 0; font-size: 22px; font-weight: 800; font-family: "Plus Jakarta Sans", sans-serif; }
.sk-note { margin: 4px 0 0; font-size: 12.5px; color: var(--mut); }
.sk-muted { font-size: 13px; color: var(--mut); }
.sk-periods, .sk-seg { display: inline-flex; flex-wrap: wrap; gap: 2px; background: var(--bg3); border-radius: 999px; padding: 4px; }
.sk-periods button, .sk-seg button { border: 0; background: transparent; border-radius: 999px; padding: 8px 13px; min-height: 36px; font-size: 12.5px; font-weight: 700; color: var(--ink2); white-space: nowrap; font-family: inherit; cursor: pointer; }
.sk-periods button.on, .sk-seg button.on { background: var(--blk); color: #fff; }
.sk-seg button b { font-family: "Plus Jakarta Sans", sans-serif; opacity: .65; margin-inline-start: 3px; }
.sk-error { display: flex; flex-direction: column; gap: 6px; background: var(--red0); color: var(--red7); border-radius: 16px; padding: 16px; font-size: 13px; }
.sk-btn { align-self: flex-start; border: 0; background: var(--red); color: #fff; border-radius: 999px; padding: 8px 16px; font-weight: 700; cursor: pointer; }
.sk-skel { display: grid; gap: 12px; }
.sk-skel div { height: 120px; border-radius: 18px; background: linear-gradient(90deg, var(--bg3), #fff, var(--bg3)); background-size: 200% 100%; animation: skShim 1.2s linear infinite; }
@keyframes skShim { to { background-position: -200% 0; } }

.sk-top { display: grid; grid-template-columns: minmax(320px, 1fr) minmax(0, 1.4fr); gap: 14px; transition: opacity .2s; }
.sk-top.dim { opacity: .55; }
.sk-hero { position: relative; overflow: hidden; background: var(--blk); color: #fff; border-radius: 22px; padding: 22px; display: flex; flex-direction: column; gap: 12px; }
.sk-hero-glow { position: absolute; inset-inline-end: -60px; top: -60px; width: 220px; height: 220px; border-radius: 50%; background: radial-gradient(circle, rgba(181,129,31,.5), rgba(181,129,31,0) 70%); pointer-events: none; }
.sk-hero-top { position: relative; display: flex; justify-content: space-between; gap: 8px; font-size: 13px; color: #e3ddd3; font-weight: 600; }
.sk-live { display: inline-flex; align-items: center; gap: 6px; font-size: 11.5px; font-weight: 700; background: rgba(255,255,255,.1); border-radius: 999px; padding: 3px 10px; }
.sk-live i { width: 7px; height: 7px; border-radius: 50%; background: #3ecf8e; }
.sk-hero-num { position: relative; font-family: "Plus Jakarta Sans", sans-serif; font-size: 50px; font-weight: 800; line-height: 1; letter-spacing: -1.5px; }
.sk-hero-num small { font-size: 15px; font-weight: 600; color: #b8b0a4; letter-spacing: 0; }
.sk-hero-sub, .sk-hero-foot { position: relative; display: flex; gap: 14px; flex-wrap: wrap; font-size: 12.5px; color: #d6cfc4; }
.sk-hero-sub b, .sk-hero-foot b { color: #fff; font-family: "Plus Jakarta Sans", sans-serif; font-weight: 800; }
.sk-cmp { position: relative; width: 100%; border-collapse: collapse; font-size: 12.5px; color: #e3ddd3; }
.sk-cmp th { font-weight: 500; font-size: 11.5px; color: #b8b0a4; text-align: end; padding: 0 6px 6px; }
.sk-cmp td { padding: 7px 6px; border-top: 1px solid rgba(255,255,255,.08); text-align: end; font-family: "Plus Jakarta Sans", sans-serif; }
.sk-cmp th:first-child, .sk-cmp td:first-child { text-align: start; padding-inline-start: 0; font-family: inherit; white-space: nowrap; }
.sk-cmp td b { color: #fff; font-size: 15px; font-weight: 800; }
.sk-cmp tr.lead td b { font-size: 18px; }
.sk-cmp td span { display: block; }
.sk-chip { display: inline-block; margin-top: 3px; font-style: normal; font-size: 11px; font-weight: 700; border-radius: 999px; padding: 1px 7px; color: var(--blk); background: #cdeeda; }
.sk-chip.down { background: #f8d7d1; }

.sk-cards { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.sk-card, .sk-panel { background: #fff; border: 1px solid var(--line); border-radius: 18px; padding: 16px; display: flex; flex-direction: column; gap: 8px; }
.sk-panel { border-radius: 22px; padding: 20px; gap: 14px; }
.sk-card-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-size: 13px; font-weight: 600; color: var(--ink2); }
.sk-card-num { font-family: "Plus Jakarta Sans", sans-serif; font-size: 28px; font-weight: 800; letter-spacing: -.6px; line-height: 1.1; }
.sk-card-num small { font-size: 12px; font-weight: 600; color: var(--mut); letter-spacing: 0; }
.sk-card-note { font-size: 11.5px; color: var(--mut); line-height: 1.45; }
.sk-card-note b { color: var(--ink2); }
.sk-bridge { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 3px; font-size: 11.5px; color: var(--mut); }
.sk-bridge li { display: flex; justify-content: space-between; gap: 8px; }
.sk-bridge li > b { color: var(--ink); font-variant-numeric: tabular-nums; white-space: nowrap; }
.sk-bridge em { font-style: normal; opacity: .8; }
.sk-bridge-open { border-top: 1px dashed var(--line); padding-top: 4px; margin-top: 2px; }
.phone .sk-bridge { font-size: 10.5px; }
.sk-tag { font-size: 11.5px; font-weight: 800; border-radius: 999px; padding: 2px 9px; background: var(--bg3); color: var(--ink2); font-family: "Plus Jakarta Sans", sans-serif; white-space: nowrap; }
.sk-tag.good { background: var(--grn0); color: var(--grn7); }
.sk-tag.bad { background: var(--red0); color: var(--red7); }
.sk-tag.mid { background: var(--gold0); color: var(--gold); }

.sk-panel-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.sk-panel-head h3 { margin: 0; font-size: 16px; font-weight: 700; }
.sk-panel-head h3 small { font-size: 12px; font-weight: 500; color: var(--mut); margin-inline-start: 6px; }
.sk-chart-wrap { overflow-x: auto; overflow-y: hidden; }
.sk-chart { height: 220px; display: grid; gap: 4px; align-items: end; min-width: 100%; }
.sk-col { height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 5px; }
.sk-col-v { font-family: "Plus Jakarta Sans", sans-serif; font-size: 10px; font-weight: 700; color: var(--ink2); white-space: nowrap; }
.sk-col-bar { width: 100%; max-width: 34px; background: var(--blk); border-radius: 7px 7px 3px 3px; transition: height .5s cubic-bezier(.3, 1, .3, 1); }
.sk-col-bar.today { background: repeating-linear-gradient(135deg, var(--gold0) 0 5px, #fff 5px 10px); border: 2px dashed var(--gold); }
.sk-col-bar.neg { background: var(--red); }
.sk-col-d { font-size: 10px; font-weight: 600; color: var(--mut); font-family: "Plus Jakarta Sans", sans-serif; }
.sk-legend { display: flex; gap: 14px; flex-wrap: wrap; font-size: 11.5px; color: var(--ink2); align-items: center; }
.sk-legend span { display: inline-flex; align-items: center; gap: 6px; }
.sk-legend i { font-style: normal; }
.sq { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
.sq.today { border: 2px dashed var(--gold); }

.sk-table-wrap { overflow-x: auto; }
.sk-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.sk-table th { font-size: 11px; font-weight: 700; color: var(--mut); text-align: start; padding: 8px 10px; border-bottom: 1px solid var(--line); white-space: nowrap; }
.sk-table td { padding: 10px; border-bottom: 1px solid var(--line); vertical-align: top; }
.sk-table tr:last-child td { border-bottom: 0; }
.sk-table .e { text-align: end; font-family: "Plus Jakarta Sans", sans-serif; white-space: nowrap; }
.sk-table td small { display: block; font-size: 11px; color: var(--mut); font-weight: 500; }
.sk-table td small.warn { color: var(--red7); font-weight: 700; }
.sk-prod { max-width: 340px; }
.sk-prod b { display: block; font-family: "Plus Jakarta Sans", sans-serif; font-size: 12px; }
.sk-prod span { display: block; color: var(--ink2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sk-flag { display: inline-block; font-size: 11px; font-weight: 700; border-radius: 999px; padding: 2px 8px; margin: 1px 2px; white-space: nowrap; }
.sk-flag.low_margin { background: var(--red0); color: var(--red7); }
.sk-flag.restock { background: var(--gold0); color: var(--gold); }
.sk-flag.scale { background: var(--grn0); color: var(--grn7); }
.sk-flag.no_sales { background: var(--bg3); color: var(--ink2); }

.sk-plist { display: flex; flex-direction: column; gap: 8px; }
.sk-pcard { border: 1px solid var(--line); border-radius: 14px; padding: 12px; display: flex; flex-direction: column; gap: 6px; }
.sk-pcard-top { display: flex; justify-content: space-between; align-items: center; font-family: "Plus Jakarta Sans", sans-serif; font-size: 13px; }
.sk-pcard-title { font-size: 12.5px; color: var(--ink2); }
.sk-pcard-nums { display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: 12px; color: var(--mut); }
.sk-pcard-nums b { color: var(--ink); font-family: "Plus Jakarta Sans", sans-serif; }

.sk-two { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr); gap: 14px; }
.sk-steps { display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 6px; }
.sk-step { background: var(--bg3); border-radius: 12px; padding: 10px 6px; text-align: center; display: flex; flex-direction: column; gap: 3px; opacity: .55; }
.sk-step.on { opacity: 1; background: #fff; border: 1px solid var(--line); }
.sk-step.live.on { background: var(--grn0); border-color: transparent; }
.sk-step.drop.on { background: var(--red0); border-color: transparent; }
.sk-step b { font-family: "Plus Jakarta Sans", sans-serif; font-size: 18px; font-weight: 800; }
.sk-step span { font-size: 11px; color: var(--ink2); font-weight: 600; }
.sk-pick { display: flex; flex-wrap: wrap; gap: 6px 18px; font-size: 12.5px; color: var(--ink2); }
.sk-pick b { font-family: "Plus Jakarta Sans", sans-serif; color: var(--ink); }
.sk-foot { margin: 0; font-size: 11.5px; color: var(--mut); line-height: 1.5; }

@media (max-width: 1180px) { .sk-top { grid-template-columns: 1fr; } }
.phone .sk-head { flex-direction: column; align-items: stretch; }
.phone .sk-periods { flex-wrap: nowrap; overflow-x: auto; border-radius: 14px; scrollbar-width: none; }
.phone .sk-periods::-webkit-scrollbar { display: none; }
.phone .sk-seg { display: flex; flex-wrap: nowrap; overflow-x: auto; border-radius: 14px; scrollbar-width: none; }
.phone .sk-hero { padding: 18px; border-radius: 18px; }
.phone .sk-hero-num { font-size: 40px; }
.phone .sk-cards { gap: 10px; }
.phone .sk-card { padding: 12px; }
.phone .sk-card-num { font-size: 21px; }
.phone .sk-card-note { font-size: 10.5px; }
.phone .sk-panel { padding: 14px; border-radius: 18px; }
.phone .sk-chart { height: 180px; gap: 2px; }
.phone .sk-col-d { font-size: 8.5px; }
.phone .sk-col-v { display: none; }
.phone .sk-two { grid-template-columns: 1fr; }
.phone .sk-steps { grid-template-columns: repeat(4, minmax(0, 1fr)); }
</style>
