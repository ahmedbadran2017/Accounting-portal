<template>
  <div class="fixed inset-0 z-[110] flex items-start justify-center p-4 sm:p-8 overflow-y-auto" style="background:rgba(28,25,23,.45)" @click.self="$emit('close')">
    <div class="bg-white rounded-[18px] shadow-modal w-full max-w-md my-8 overflow-hidden">
      <div class="flex items-center gap-2.5 px-5 py-4 border-b border-line">
        <div class="flex-1 min-w-0">
          <div class="text-lead font-bold">{{ L("Record a payout", "تسجيل صرف", "Enregistrer un versement") }} · {{ inv.name }}</div>
          <div class="text-micro text-ink-3">{{ L("Dr his profit account / Cr the bank", "مدين حساب أرباحه / دائن البنك", "Débit bénéfices / Crédit banque") }}</div>
        </div>
        <button type="button" class="text-ink-3 hover:text-ink" :aria-label="L('Close', 'إغلاق', 'Fermer')" @click="$emit('close')"><Icon name="close" :size="18" /></button>
      </div>
      <div v-if="!inv.profit_account" class="p-5 text-base2 text-tone-warn">{{ L("He has no profit account yet — set one in his terms.", "مالوش حساب أرباح لسه — حدده في الشروط.", "Pas de compte de bénéfices.") }}</div>
      <div v-else class="p-5 space-y-3.5">
        <div class="rounded-[12px] bg-app-warm2 px-3.5 py-2.5 text-small">
          <div class="text-ink-3">{{ L("Profit account", "حساب الأرباح", "Compte") }}</div>
          <div class="font-semibold">{{ inv.profit_account }} · {{ inv.profit_currency }}</div>
          <div v-if="owed !== null" class="mt-1 text-ink-3">{{ L("Owed on closed cycles:", "المستحق على الدورات المقفولة:", "Dû :") }} <span class="tnum font-semibold text-ink" dir="ltr">{{ signed(owed, 2) }} USD</span></div>
        </div>
        <div class="grid grid-cols-2 gap-3">
          <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Amount", "المبلغ", "Montant") }} ({{ inv.profit_currency }})</span>
            <input v-model.number="amount" type="number" min="0" step="0.01" class="fld fld-md w-full mt-1 tnum" dir="ltr" />
          </label>
          <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Date", "التاريخ", "Date") }}</span>
            <input v-model="date" type="date" class="fld fld-md w-full mt-1" dir="ltr" />
          </label>
        </div>
        <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Paid from", "اتدفع من", "Payé depuis") }} ({{ L("same currency", "نفس العملة", "même devise") }})</span>
          <SearchSelect v-model="bank" :items="bankItems" class="mt-1" :placeholder="L('pick a bank or cash account…', 'اختار بنك أو خزنة…', 'choisir…')" :empty-text="L('No bank or cash account in this currency', 'مفيش بنك أو خزنة بالعملة دي', 'Aucun compte')" />
        </label>
        <label class="block"><span class="text-micro font-semibold text-ink-3">{{ L("Note", "ملاحظة", "Note") }}</span>
          <input v-model="note" class="fld fld-md w-full mt-1" />
        </label>
        <div v-if="error" class="text-small text-tone-bad">{{ error }}</div>
      </div>
      <div class="flex justify-end gap-2 px-5 py-3.5 border-t border-line bg-app-warm2">
        <UiButton variant="secondary" size="sm" @click="$emit('close')">{{ L("Cancel", "إلغاء", "Annuler") }}</UiButton>
        <UiButton v-if="inv.profit_account" variant="primary" size="sm" :disabled="busy || !(amount > 0) || !bank" @click="save">{{ L("Record", "سجّل", "Enregistrer") }}</UiButton>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import api from "@/services/api";
import Icon from "@/components/Icon.vue";
import UiButton from "@/components/UiButton.vue";
import SearchSelect from "@/components/SearchSelect.vue";
import { newClientKey } from "@/utils/helpers";
import { A, useInv } from "./useInv";

const props = defineProps({ inv: { type: Object, required: true } });
const emit = defineEmits(["close", "done"]);
const { L, signed } = useInv();

const amount = ref(null);
// minted when the form opens: a double-click reuses it, a genuine second payout gets its own
const clientKey = newClientKey();
const date = ref(new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10));
const bank = ref("");
const note = ref("");
const banks = ref([]);
const busy = ref(false);
const error = ref("");
const owed = computed(() => (props.inv.cycles || []).some((c) => c.status === "closed" || c.status === "posted") ? props.inv.balance_closed : null);
const bankItems = computed(() => banks.value.filter((b) => b.currency === props.inv.profit_currency)
  .map((b) => ({ value: b.name, label: b.name, sub: `${b.type} · ${b.currency}` })));

onMounted(async () => {
  try { banks.value = (await api.call(`${A}.account_choices`, { account: props.inv.account }, { fresh: true }))?.bank || []; }
  catch { banks.value = []; }
});

async function save() {
  busy.value = true; error.value = "";
  try {
    const r = await api.call(`${A}.record_payout`, { client_key: clientKey, account: props.inv.account, amount: amount.value, bank_account: bank.value, posting_date: date.value, note: note.value });
    emit("done", r?.status === "Posted"
      ? L("Payout booked as ", "الصرف اتقيد في ", "Versement comptabilisé : ") + (r.voucher_no || "")
      : L("Payout sent for approval.", "الصرف اتبعت للاعتماد.", "Versement envoyé pour approbation."));
  } catch (e) { error.value = e?.message || String(e); }
  finally { busy.value = false; }
}
</script>
