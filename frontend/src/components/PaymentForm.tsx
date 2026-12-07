import { CreditCard, Lock } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Field, FormError, Input } from "@/components/ui/form";
import { checkCard, formatCardNumber, formatExpiry, digitsOnly, TEST_CARD, type CardErrors, type CardFields } from "@/lib/card";
import { euros } from "@/lib/format";

const EMPTY: CardFields = { number: "", expiry: "", cvc: "" };

/**
 * DEMO payment by card. The form looks like a real one, but:
 *  - the three fields are checked here, in the browser (lib/card.ts);
 *  - `onPay` is called WITHOUT them: the card never leaves this component, so it cannot be
 *    sent, stored or logged by the server;
 *  - the fields have no `name` and the browser is asked not to remember them.
 * No payment service is called and no money is taken.
 */
export function PaymentForm({
  amount,
  submitting,
  error,
  onPay,
}: {
  amount: number;
  submitting: boolean;
  error?: string;
  onPay: () => void;
}) {
  const [card, setCard] = useState<CardFields>(EMPTY);
  const [errors, setErrors] = useState<CardErrors>({});
  const set = (key: keyof CardFields, value: string) => {
    setCard((current) => ({ ...current, [key]: value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
  };

  function submit(event: FormEvent) {
    event.preventDefault();
    const found = checkCard(card);
    setErrors(found);
    if (Object.keys(found).length > 0) return;
    onPay();
  }

  return (
    <form onSubmit={submit} noValidate autoComplete="off" className="flex flex-col gap-5">
      <div role="note" className="flex items-start gap-3 rounded-label border-2 border-encre bg-bleu px-4 py-3">
        <CreditCard className="mt-0.5 size-5 shrink-0" aria-hidden />
        <div>
          <p className="font-bold">Paiement de démonstration, aucune somme n'est débitée</p>
          <p className="text-sm">Aucune carte n'est enregistrée.</p>
        </div>
      </div>

      <Field label="Numéro de carte" htmlFor="card-number" error={errors.number}>
        <Input
          id="card-number"
          inputMode="numeric"
          autoComplete="off"
          placeholder="1234 5678 9012 3456"
          value={card.number}
          onChange={(event) => set("number", formatCardNumber(event.target.value))}
        />
      </Field>
      <div className="grid grid-cols-2 gap-4">
        <Field label="Date d'expiration" htmlFor="card-expiry" error={errors.expiry}>
          <Input
            id="card-expiry"
            inputMode="numeric"
            autoComplete="off"
            placeholder="MM/AA"
            value={card.expiry}
            onChange={(event) => set("expiry", formatExpiry(event.target.value))}
          />
        </Field>
        <Field label="CVC" htmlFor="card-cvc" error={errors.cvc}>
          <Input
            id="card-cvc"
            inputMode="numeric"
            autoComplete="off"
            placeholder="123"
            value={card.cvc}
            onChange={(event) => set("cvc", digitsOnly(event.target.value).slice(0, 4))}
          />
        </Field>
      </div>
      <Button type="button" variant="link" size="sm" className="self-start" onClick={() => { setCard(TEST_CARD); setErrors({}); }}>
        Remplir avec une carte de test
      </Button>

      <FormError message={error} />
      <Button type="submit" size="lg" loading={submitting}>
        <Lock aria-hidden />
        Payer {euros(amount)}
      </Button>
    </form>
  );
}
