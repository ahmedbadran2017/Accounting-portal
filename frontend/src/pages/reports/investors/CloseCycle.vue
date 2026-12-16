<template>
  <div class="fixed inset-0 z-[110] flex items-start justify-center p-4 sm:p-8 overflow-y-auto" style="background:rgba(28,25,23,.45)" @click.self="dismiss">
    <div class="bg-white rounded-[18px] shadow-modal w-full max-w-2xl my-6 overflow-hidden">
      <div class="flex items-center gap-2.5 px-5 py-4 border-b border-line">
        <div class="flex-1 min-w-0">
          <div class="text-lead font-bold">{{ L("Close a cycle", "إقفال دورة", "Clôturer un cycle") }} · {{ inv.name }}</div>
          <div class="text-micro text-ink-3">{{ period(cycle.from, cycle.to) }}</div>
        </div>
        <button type="button" class="text-ink-3 hover:text-ink" :aria-label="L('Close', 'إغلاق', 'Fermer')" @click="dismiss"><Icon name="close" :size="18" /></button>
      </div>

      <ol class="grid grid-cols-4 gap-1.5 px-5 pt-4">
        <li v-for="(s, i) in STEPS" :key="i">
          <button type="button" class="w-full h-10 rounded-[10px] text-small font-semibold flex items-center gap-2 px-2.5 border"
                  :class="step === i ? 'bg-ink text-white border-ink' : 'bg-white border-line-2 text-ink-2'"
                  :disabled="i > maxStep" @click="step = i">
            <span class="w-5 h-5 rounded-full grid place-items-center text-micro" :class="i < step ? 'bg-success text-white' : step === i ? 'bg-white text-ink' : 'bg-app-warm2'">{{ i + 1 }}</span>
            <span class="truncate">{{ s() }}</span>
          </button>
        </li>
      </ol>

      <div class="p-5 space-y-3.5 min-h-[260px]">
        <!-- 1 · is it closable -->
        <template v-if="step === 0">
          <div class="text-lead font-bold">{{ L("Is the cycle ready?", "الدورة جاهزة؟", "Le cycle est-il prêt ?") }}</div>
          <ul class="space-y-2 text-base2">
            <li class="flex gap-2 items-start"><Check :ok="true" />{{ L("All its months are finished:", "كل شهورها خلصت:", "Tous ses mois sont finis :") }} {{ cycle.months.map(m => monthName(m, false)).join(" · ") }}</li>
            <li class="flex gap-2 items-start"><Check :ok="!issues.length" />
              <span v-if="!issues.length">{{ L("Sales, cost, Cathedis and advertising are booked for every month.", "المبيعات والتكلفة وCathedis والإعلانات متسجلين كل شهر.", "Ventes, coûts, Cathedis et pub saisis.") }}</span>
              <span v-else>{{ issues.join(" · ") }} — {{ L("closing freezes the figures as they are now.", "الإقفال هيجمّد الأرقام زي ما هي دلوقتي.", "la clôture fige les chiffres actuels.") }}</span>
            </li>
            <li class="flex gap-2 items-start"><Check :ok="inv.terms.configured" />
              <span v-if="inv.terms.configured">{{ L("His terms are recorded.", "شروطه متسجلة.", "Conditions enregistrées.") }}</span>
              <span v-else>{{ L("His terms are not recorded — the defaults are used: Mudaraba, 50% to the operator, loss carried forward.", "شروطه مش متسجلة — الافتراضي: مضاربة، 50% للتشغيل، الخسارة بتترحّل.", "Conditions par défaut utilisées.") }}</span>
            </li>
          </ul>
        </template>

        <!-- 2 · the sum, line by line -->
        <template v-else-if="step === 1">
          <div class="text-lead font-bold">{{ L("The sum, line by line", "الحساب سطر بسطر", "Le calcul, ligne par ligne") }} <span class="text-micro text-ink-3">USD</span></div>
          <div class="rounded-[12px] border border-line overflow-hidden text-base2">
            <div v-for="m in rows" :key="m.month" class="flex items-center gap-3 px-4 py-2 border-b border-line-hair">
              <span class="w-24">{{ monthName(m.month) }}</span>
              <span class="flex-1 text-micro text-ink-3 tnum" dir="ltr">{{ signed(m.profit) }} × {{ fmt(m.share_pct, 1) }}%</span>
              <span class="tnum" :class="m.gross < 0 ? 'text-tone-bad' : ''" dir="ltr">{{ signed(m.gross) }}</span>
            </div>
            <div class="flex justify-between px-4 py-2 border-b border-line-hair bg-app-warm2"><span>{{ L("His slice of the profit", "ربح حصته", "Bénéfice de sa part") }}</span><span class="tnum font-bold" dir="ltr">{{ signed(cycle.gross) }}</span></div>
            <div v-if="cycle.carry_in" class="flex justify-between px-4 py-2 border-b border-line-hair"><span>{{ L("+ loss carried from the last cycle", "+ خسارة مرحّلة من الدورة اللي فاتت", "+ perte reportée") }}</span><span class="tnum text-tone-bad" dir="ltr">{{ signed(cycle.carry_in) }}</span></div>
            <div class="flex justify-between px-4 py-2 border-b border-line-hair"><span>{{ L("× his part", "× نصيبه", "× sa part") }}</span><span class="tnum" dir="ltr">{{ fmt(100 - inv.terms.operator_pct) }}%</span></div>
            <div class="flex justify-between px-4 py-2.5 bg-ink text-white"><span class="font-bold">{{ L("= his amount for the cycle", "= نصيبه من الدورة", "= sa part du cycle") }}</span><span class="tnum font-extrabold" dir="ltr">{{ signed(cycle.amount, 2) }}</span></div>
            <div v-if="inv.currency !== 'USD'" class="flex justify-between px-4 py-2 text-small text-ink-3"><span>{{ L("in his currency, at today's rate", "بعملته، على سعر النهارده", "dans sa devise, au taux du jour") }}</span><span class="tnum" dir="ltr">{{ signed(cycle.amount * inv.rate_now, 2) }} {{ inv.currency }}</span></div>
          </div>
          <div v-if="cycle.carry_out" class="text-small text-tone-warn">{{ L("The cycle lost money: nothing is due, and", "الدورة خسرت: مفيش مستحق، و", "Cycle en perte : rien n'est dû, et") }} <span class="tnum" dir="ltr">{{ signed(cycle.carry_out) }}</span> {{ L("is carried into his next cycle.", "بتترحّل على دورته الجاية.", "est reporté au cycle suivant.") }}</div>
          <div v-else-if="cycle.amount < 0" class="text-small text-tone-warn">{{ L("The cycle lost money and his terms put the loss on his capital.", "الدورة خسرت وشروطه بتحمّل الخسارة على رأس ماله.", "Perte imputée à son capital.") }}</div>
          <div v-if="cycle.drawn" class="text-small text-ink-2">{{ L("Paid to him during these months:", "اتصرف له في الشهور دي:", "Versé pendant ces mois :") }} <span class="tnum font-semibold" dir="ltr">{{ fmt(cycle.drawn, 2) }} USD</span></div>
        </template>

        <!-- 3 · approve -->
        <template v-else-if="step === 2">
          <div class="text-lead font-bold">{{ L("Approve", "اعتماد", "Approuver") }}</div>
          <p class="text-base2 text-ink-2 leading-relaxed">{{ L("Closing freezes these figures with the date and your name. If an entry in these months changes later, the cycle keeps its frozen figures; reopen it to work it out again.",
            "الإقفال بيجمّد الأرقام دي بالتاريخ واسمك. لو قيد في الشهور دي اتعدل بعدين، الدورة بتفضل على أرقامها؛ افتحها تاني عشان تتحسب من جديد.",
            "La clôture fige ces chiffres avec la date et votre nom.") }}</p>
          <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Note for the investor (printed on his statement)", "ملاحظة للمستثمر (بتطلع في الكشف)", "Note pour l'investisseur") }}</span>
            <textarea v-model="note" rows="3" class="fld w-full mt-1 text-[16px] sm:text-base2"></textarea>
          </label>
          <label class="flex items-center gap-2.5 text-base2"><input v-model="agree" type="checkbox" class="w-5 h-5" />{{ L("I checked the figures and approve the cycle", "راجعت الأرقام وبعتمد الدورة", "J'ai vérifié et j'approuve") }}</label>
        </template>

        <!-- 4 · done, and booking -->
        <template v-else>
          <div class="text-lead font-bold text-tone-good">{{ L("Cycle closed", "الدورة اتقفلت", "Cycle clôturé") }}</div>
          <p class="text-base2 text-ink-2">{{ L("His amount:", "نصيبه:", "Sa part :") }} <span class="tnum font-bold" dir="ltr">{{ signed(cycle.amount, 2) }} USD</span></p>
          <template v-if="cycle.amount > 0">
            <div class="rounded-[12px] border border-line p-3.5 text-small space-y-1">
              <div class="font-bold text-base2">{{ L("Book the allocation", "قيد توزيع الربح", "Comptabiliser l'affectation") }}</div>
              <template v-if="inv.terms.distribution_account && inv.terms.profit_account">
                <div class="flex justify-between"><span>{{ L("Dr", "مدين", "Débit") }} {{ inv.terms.distribution_account }}</span></div>
                <div class="flex justify-between"><span>{{ L("Cr", "دائن", "Crédit") }} {{ inv.terms.profit_account }}</span></div>
                <div class="pt-2"><UiButton variant="primary" size="sm" :disabled="busy" @click="book">{{ L("Book it now", "قيدها دلوقتي", "Comptabiliser") }}</UiButton></div>
              </template>
              <div v-else class="text-tone-warn">{{ L("Set his profit account and the distribution account in his terms to book it from here. The cycle stays closed meanwhile.", "حدد حساب أرباحه وحساب التوزيع في الشروط عشان تقيدها من هنا. الدورة فاضلة مقفولة.", "Renseignez les comptes dans ses conditions.") }}</div>
            </div>
          </template>
        </template>
        <div v-if="error" class="text-small text-tone-bad">{{ error }}</div>
      </div>

      <div class="flex justify-between gap-2 px-5 py-3.5 border-t border-line bg-app-warm2">
        <UiButton variant="secondary" size="sm" :disabled="step === 0 || step === 3" @click="step--">{{ L("Back", "رجوع", "Retour") }}</UiButton>
        <UiButton v-if="step < 2" variant="primary" size="sm" @click="next">{{ L("Next", "التالي", "Suivant") }}</UiButton>
        <UiButton v-else-if="step === 2" variant="primary" size="sm" :disabled="!agree || busy" @click="approve">{{ L("Close the cycle", "اقفل الدورة", "Clôturer") }}</UiButton>
        <UiButton v-else variant="secondary" size="sm" @click="$emit('done', doneText)">{{ L("Done", "تمام", "Terminé") }}</UiButton>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, h } from "vue";
import api from "@/services/api";
import Icon from "@/components/Icon.vue";
import UiButton from "@/components/UiButton.vue";
import { A, useInv } from "./useInv";

const props = defineProps({ inv: { type: Object, required: true }, cycle: { type: Object, required: true } });
const emit = defineEmits(["close", "done"]);
const { L, fmt, signed, monthName, period, flagText } = useInv();

const Check = (p) => h("span", { class: "w-5 h-5 rounded-full grid place-items-center text-micro font-bold flex-shrink-0 mt-0.5 " + (p.ok ? "bg-tone-goodbg text-tone-good" : "bg-tone-warnbg text-tone-warn") }, p.ok ? "✓" : "!");

const STEPS = [
  () => L("Check", "مراجعة", "Vérifier"),
  () => L("The sum", "الحساب", "Calcul"),
  () => L("Approve", "اعتماد", "Approuver"),
  () => L("Book", "القيد", "Comptabiliser"),
];
const step = ref(0);
const maxStep = ref(0);
const note = ref("");
const agree = ref(false);
const busy = ref(false);
const error = ref("");
const doneText = ref("");

const rows = computed(() => props.inv.months.filter((m) => props.cycle.months.includes(m.month)));
const issues = computed(() => props.cycle.flags.filter((f) => f !== "open").map(flagText));

// once the cycle is closed, leaving by ✕ must still refresh the page behind
function dismiss() { if (step.value === 3) emit("done", doneText.value); else emit("close"); }

function next() { step.value += 1; maxStep.value = Math.max(maxStep.value, step.value); }

let record = null;
async function approve() {
  busy.value = true; error.value = "";
  try {
    const r = await api.call(`${A}.close_cycle`, { account: props.inv.account, date_from: props.cycle.from, note: note.value });
    record = r.record;
    doneText.value = L("Cycle closed.", "الدورة اتقفلت.", "Cycle clôturé.");
    step.value = 3; maxStep.value = 3;
  } catch (e) { error.value = e?.message || String(e); }
  finally { busy.value = false; }
}

async function book() {
  busy.value = true; error.value = "";
  try {
    const r = await api.call(`${A}.post_cycle`, { name: record });
    emit("done", r?.status === "Posted"
      ? L("Cycle closed and booked as ", "الدورة اتقفلت واتقيدت في ", "Clôturé et comptabilisé : ") + (r.voucher_no || "")
      : L("Cycle closed; the entry waits for approval.", "الدورة اتقفلت؛ القيد مستني الاعتماد.", "Clôturé ; écriture en attente."));
  } catch (e) { error.value = e?.message || String(e); }
  finally { busy.value = false; }
}
</script>
