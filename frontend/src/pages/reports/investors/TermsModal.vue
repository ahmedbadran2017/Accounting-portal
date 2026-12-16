<template>
  <div class="fixed inset-0 z-[110] flex items-start justify-center p-4 sm:p-8 overflow-y-auto" style="background:rgba(28,25,23,.45)" @click.self="$emit('close')">
    <div class="bg-white rounded-[18px] shadow-modal w-full max-w-xl my-6 overflow-hidden">
      <div class="flex items-center gap-2.5 px-5 py-4 border-b border-line">
        <div class="flex-1 min-w-0">
          <div class="text-lead font-bold">{{ L("Terms", "الشروط", "Conditions") }} · {{ inv.name }}</div>
          <div class="text-micro text-ink-3">
            <template v-if="inv.terms.updated_on">{{ L("last changed", "آخر تعديل", "modifié le") }} {{ inv.terms.updated_on }} · {{ inv.terms.updated_by }}</template>
            <template v-else>{{ L("not recorded yet — these are the defaults", "لسه ما اتسجلتش — دي القيم الافتراضية", "non enregistrées — valeurs par défaut") }}</template>
          </div>
        </div>
        <button type="button" class="text-ink-3 hover:text-ink" :aria-label="L('Close', 'إغلاق', 'Fermer')" @click="$emit('close')"><Icon name="close" :size="18" /></button>
      </div>

      <div class="p-5 space-y-4">
        <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Name shown on screen and statement", "الاسم اللي بيظهر في الصفحة والكشف", "Nom affiché") }}</span>
          <input v-model="f.display_name" :disabled="ro" class="fld fld-md w-full mt-1" />
        </label>

        <fieldset>
          <legend class="text-micro font-semibold text-ink-3 mb-1">{{ L("Deal", "نوع الاتفاق", "Accord") }}</legend>
          <div class="grid grid-cols-2 gap-2">
            <label v-for="o in DEALS" :key="o.k" class="rounded-[12px] border px-3 py-2.5 flex gap-2 items-start cursor-pointer" :class="f.deal === o.k ? 'border-ink border-2' : 'border-line-2'">
              <input v-model="f.deal" type="radio" :value="o.k" :disabled="ro" class="mt-1" />
              <span><span class="font-bold text-base2">{{ o.t() }}</span><br /><span class="text-micro text-ink-3">{{ o.h() }}</span></span>
            </label>
          </div>
        </fieldset>

        <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Operator's share %", "نسبة التشغيل %", "Part de l'opérateur %") }}</span>
            <input v-model.number="f.operator_pct" type="number" min="0" max="100" :disabled="ro || f.deal === 'loan'" class="fld fld-md w-full mt-1 tnum" dir="ltr" />
          </label>
          <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Cycle", "الدورة", "Cycle") }}</span>
            <select v-model.number="f.cycle_months" :disabled="ro" class="fld fld-md w-full mt-1">
              <option v-for="n in 12" :key="n" :value="n">{{ cycleLabel(n) }}</option>
            </select>
          </label>
          <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Counted from", "الحساب من", "Compté depuis") }}</span>
            <input v-model="f.start" type="month" min="2026-01" :disabled="ro" class="fld fld-md w-full mt-1" dir="ltr" />
          </label>
          <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Ends in (last month)", "ينتهي في (آخر شهر)", "Se termine en (dernier mois)") }}</span>
            <input v-model="f.end" type="month" :min="f.start || '2026-01'" :disabled="ro" class="fld fld-md w-full mt-1" dir="ltr" />
            <span class="block text-micro text-ink-3 mt-0.5">{{ f.end ? L("his capital is due back after it", "رأس ماله بيرجعله بعده", "capital à rendre ensuite") : L("empty = no end date", "فاضي = من غير نهاية", "vide = sans fin") }}</span>
          </label>
        </div>

        <fieldset v-if="f.deal === 'mudaraba'">
          <legend class="text-micro font-semibold text-ink-3 mb-1">{{ L("If a cycle loses money", "لو الدورة خسرت", "Si un cycle perd") }}</legend>
          <div class="space-y-1.5 text-base2">
            <label class="flex gap-2 items-start"><input v-model="f.loss_mode" type="radio" value="carry" :disabled="ro" class="mt-1" />
              <span>{{ L("Carry it into his next cycle (nothing paid until it is earned back)", "تترحّل على دورته الجاية (مفيش صرف لحد ما تتعوض)", "Reportée au cycle suivant") }}</span></label>
            <label class="flex gap-2 items-start"><input v-model="f.loss_mode" type="radio" value="capital" :disabled="ro" class="mt-1" />
              <span>{{ L("Take it off his capital — in a Mudaraba the loss falls on the capital in full, not half", "تتخصم من رأس ماله — في المضاربة الخسارة على رأس المال كلها مش نصها", "Imputée à son capital") }}</span></label>
          </div>
        </fieldset>

        <div class="grid sm:grid-cols-2 gap-3">
          <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("His profit account", "حساب أرباحه", "Compte de bénéfices") }}</span>
            <SearchSelect v-model="f.profit_account" :items="profitItems" :disabled="ro" class="mt-1" :placeholder="L('pick an account…', 'اختار حساب…', 'choisir…')" />
          </label>
          <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Distribution account (debited at close)", "حساب التوزيع (مدين عند الإقفال)", "Compte de distribution") }}</span>
            <SearchSelect v-model="f.distribution_account" :items="distItems" :disabled="ro" class="mt-1" :placeholder="L('pick an account…', 'اختار حساب…', 'choisir…')" />
          </label>
        </div>
        <div v-if="ccyMismatch" class="text-small text-tone-warn">{{ L("These two accounts are in different currencies — booking a cycle needs them in the same one.", "الحسابين بعملتين مختلفتين — قيد الدورة محتاجهم بنفس العملة.", "Devises différentes : la comptabilisation exige la même.") }}</div>

        <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Note (what was agreed, in words)", "ملاحظة (الاتفاق بالكلام)", "Note") }}</span>
          <textarea v-model="f.note" rows="2" :disabled="ro" class="fld w-full mt-1"></textarea>
        </label>
        <div v-if="ro" class="text-small text-ink-3">{{ L("Only the Super Admin changes terms.", "السوبر أدمن بس اللي بيعدل الشروط.", "Seul le Super Admin modifie.") }}</div>
        <div v-if="error" class="text-small text-tone-bad">{{ error }}</div>
      </div>

      <div class="flex justify-end gap-2 px-5 py-3.5 border-t border-line bg-app-warm2">
        <UiButton variant="secondary" size="sm" @click="$emit('close')">{{ L("Cancel", "إلغاء", "Annuler") }}</UiButton>
        <UiButton v-if="!ro" variant="primary" size="sm" :disabled="busy" @click="save">{{ L("Save terms", "حفظ الشروط", "Enregistrer") }}</UiButton>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from "vue";
import api from "@/services/api";
import Icon from "@/components/Icon.vue";
import UiButton from "@/components/UiButton.vue";
import SearchSelect from "@/components/SearchSelect.vue";
import { A, useInv } from "./useInv";

const props = defineProps({ inv: { type: Object, required: true } });
const emit = defineEmits(["close", "saved"]);
const { L } = useInv();

// any length from 1 to 12 months: each investor's agreement sets its own (e.g. 4 months)
function cycleLabel(n) {
  const named = { 1: L("monthly", "كل شهر", "mensuel"), 3: L("quarterly", "كل 3 شهور", "trimestriel"),
                  6: L("half-yearly", "كل 6 شهور", "semestriel"), 12: L("yearly", "كل سنة", "annuel") };
  const ar = n === 2 ? "كل شهرين" : `كل ${n} ${n > 10 ? "شهر" : "شهور"}`;
  return named[n] || L(`every ${n} months`, ar, `tous les ${n} mois`);
}

const ro = computed(() => !props.inv.can_manage);
const t = props.inv.terms;
const f = reactive({
  display_name: t.display_name, deal: t.deal, operator_pct: t.operator_pct, cycle_months: t.cycle_months,
  start: (t.start || "").slice(0, 7), end: (t.end || "").slice(0, 7), loss_mode: t.loss_mode, profit_account: t.profit_account || "",
  distribution_account: t.distribution_account || "", note: t.note || "",
});
const DEALS = [
  { k: "mudaraba", t: () => L("Mudaraba", "مضاربة", "Moudaraba"), h: () => L("a share of the profit his money makes", "نسبة من ربح فلوسه", "part du bénéfice") },
  { k: "loan", t: () => L("Loan", "قرض", "Prêt"), h: () => L("paid back with no profit", "بيرجع من غير ربح", "remboursé sans bénéfice") },
];
const accounts = ref([]);
const dists = ref([]);
const busy = ref(false);
const error = ref("");

const asItem = (a) => ({ value: a.name, label: a.name, sub: `${a.root_type} · ${a.currency}` });
const profitItems = computed(() => accounts.value.map(asItem));
const distItems = computed(() => dists.value.map(asItem));
const ccyOf = (n) => ([...accounts.value, ...dists.value].find((a) => a.name === n) || {}).currency;
const ccyMismatch = computed(() => f.profit_account && f.distribution_account && ccyOf(f.profit_account) !== ccyOf(f.distribution_account));

onMounted(async () => {
  try {
    const r = await api.call(`${A}.account_choices`, { account: props.inv.account }, { fresh: true });
    accounts.value = r?.profit || []; dists.value = r?.distribution || [];
  } catch { accounts.value = []; dists.value = []; }
});

async function save() {
  busy.value = true; error.value = "";
  try {
    await api.call(`${A}.set_investor_terms`, { account: props.inv.account, terms: JSON.stringify({ ...f, start: f.start ? `${f.start}-01` : null, end: f.end || null }) });
    emit("saved", L("Terms saved.", "الشروط اتحفظت.", "Conditions enregistrées."));
  } catch (e) { error.value = e?.message || String(e); }
  finally { busy.value = false; }
}
</script>
