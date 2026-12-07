/**
 * Checks of the DEMO payment form, done in the browser only.
 *
 * Nothing typed in the card form leaves this page: the number, the date and the security code
 * are never sent to the server (the order API does not take them), never stored, never logged.
 * No payment service is called and no money is taken.
 */

export type CardFields = { number: string; expiry: string; cvc: string };
export type CardErrors = Partial<Record<keyof CardFields, string>>;

/** A card number accepted by the form, offered to fill it in one tap during a demo. */
export const TEST_CARD: CardFields = { number: "4242 4242 4242 4242", expiry: "12/30", cvc: "123" };

export function digitsOnly(value: string): string {
  return value.replace(/\D/g, "");
}

/** "4242424242424242" -> "4242 4242 4242 4242" */
export function formatCardNumber(value: string): string {
  return digitsOnly(value).slice(0, 19).replace(/(.{4})/g, "$1 ").trim();
}

/** "1230" -> "12/30" */
export function formatExpiry(value: string): string {
  const digits = digitsOnly(value).slice(0, 4);
  return digits.length > 2 ? `${digits.slice(0, 2)}/${digits.slice(2)}` : digits;
}

/** Luhn check: the last digit of a card number is a checksum of the others. */
export function passesLuhn(number: string): boolean {
  const digits = digitsOnly(number);
  let sum = 0;
  for (let index = 0; index < digits.length; index++) {
    let digit = Number(digits[digits.length - 1 - index]);
    if (index % 2 === 1) {
      digit *= 2;
      if (digit > 9) digit -= 9;
    }
    sum += digit;
  }
  return digits.length > 0 && sum % 10 === 0;
}

/** Messages for the fields that are wrong (empty object = the form can be sent). */
export function checkCard(card: CardFields, now = new Date()): CardErrors {
  const errors: CardErrors = {};

  const number = digitsOnly(card.number);
  if (number.length < 13 || number.length > 19 || !passesLuhn(number)) {
    errors.number = "Numéro de carte invalide.";
  }

  const match = /^(\d{2})\/(\d{2})$/.exec(card.expiry);
  const month = match ? Number(match[1]) : 0;
  if (!match || month < 1 || month > 12) {
    errors.expiry = "Date au format MM/AA.";
  } else {
    // A card is valid until the end of its month.
    const end = new Date(2000 + Number(match[2]), month, 1);
    if (end <= now) errors.expiry = "Carte expirée.";
  }

  if (!/^\d{3,4}$/.test(card.cvc)) errors.cvc = "3 chiffres au dos de la carte.";
  return errors;
}
