"""Fixed synthetic challenge, one row per wording. Never imported by model training."""
from collections import Counter
from app.mail_intent import evaluate

CASES = {
"issued": [
"We've initiated your refund of ₹749 today.",
"Good news! INR 749 has been refunded to the source.",
"Your reimbursement of Rs. 749 is complete.",
"Following cancellation, we have sent ₹749 back to your card.",
"Refund processed successfully. Amount: ₹749.",
"₹749 refund issued to original payment instrument.",
"Refund of INR 749 successfully processed. Allow five days for settlement.",
"We've paid ₹749 back via UPI.",
"An amount of ₹749 was returned to your wallet.",
"Your partial refund of ₹749 has now been issued."],
"rejected": [
"We couldn't issue your refund of ₹749.",
"Unfortunately ₹749 cannot be refunded.",
"The bank declined our refund of ₹749.",
"Refund of ₹749 initiated earlier has failed.",
"Your refund of ₹749 has been cancelled.",
"We haven't refunded ₹749 to your card.",
"Your request for a ₹749 refund was unsuccessful.",
"Refund denied for amount ₹749."],
"ambiguous": [
"Was your refund of ₹749 processed?",
"Check whether we issued a refund of ₹749.",
"Still waiting for your ₹749 refund?",
"Support ticket: customer says we refunded ₹749.",
"Refund of ₹749 is under review.",
"Your refund of ₹749 is subject to inspection.",
"Please confirm if you have been refunded ₹749.",
"How to tell whether we sent ₹749 back"],
"expected": [
"We'll return ₹749 within two days.",
"Your refund of ₹749 is due next Friday.",
"We shall reimburse ₹749 after collection.",
"A credit of ₹749 will reach your card soon.",
"₹749 refund is set to be processed tomorrow."],
"credited": [
"Refund credit received in savings account: ₹749.",
"A/c XX18 credited by INR 749 via UPI.",
"Card ending 4545 has received a credit of ₹749.",
"₹749 deposited in your bank account.",
"Refund of ₹749 posted to card today."],
"promotion": [
"Earn ₹749 on your next order!",
"Enjoy guaranteed refunds up to ₹749 this weekend.",
"Spend ₹749 and get your money back.",
"Limited time deal: ₹749 cashback.",
"Refer friends for a ₹749 bonus."],
"purchase": [
"Your ₹749 package was delivered today.",
"Thanks for paying INR 749.",
"₹749 has been deducted from your balance.",
"Your purchase of ₹749 is confirmed.",
"Invoice attached for ₹749."],
"return": [
"Courier collected your ₹749 item today.",
"Return shipment worth ₹749 is in transit.",
"Pickup for your ₹749 return is confirmed.",
"Return label ready for your ₹749 item.",
"Warehouse received your ₹749 return."],
"reversal": [
"₹749 has been reversed to source.",
"Reversal successful for INR 749.",
"₹749 debit reversed by your bank.",
"Transaction reversal of ₹749 confirmed.",
"Your card charge of ₹749 was reversed."]}


def run(samples=CASES):
    stats = Counter()
    misses = []
    for label, cases in samples.items():
        for idx, text in enumerate(cases):
            domain = f"shop{idx}.invalid"
            headers = [dict(name="From",value="service@"+domain),
                       dict(name="Authentication-Results",value="mx.google.com; dmarc=pass header.from="+domain)]
            r = evaluate(headers, domain, text+" Order ID: HJ849201")
            pos = label == "issued"
            selected = r.decision == "candidate"
            if label != r.intent or pos != selected:
                misses.append([text, label, r.intent, r.decision])
            stats["total"] += 1
            stats["correct"] += r.intent == label
            stats["issued"] += pos
            stats["selected"] += selected
            stats["hits"] += selected and pos and r.amount_paise == 74900 and r.order == "HJ849201"
    return dict(stats, errors=misses)




# Additional audit written after tuning. Preserve all errors for the dashboard.
AUDIT = {
    "issued": [
        "BlueRail | Ticket voided. Your refund of ₹749 was issued yesterday.",
        "We initiated a refund of ₹749 for the cancelled subscription.",
        "We have returned ₹749 via your chosen payment method.",
        "Payment update — a refund of ₹749 has been processed.",
        "We issued a refund of ₹749. Please do not reply to this message.",
        "Refund of ₹749 initiated. It will reflect within 48 hours.",
        "Your account update: we have refunded ₹749 for the damaged product.",
        "₹749 has been refunded to your original mode of payment.",
        "We've sent ₹749 back; allow 3 business days.",
        "The seller processed your refund of ₹749. Questions? Contact us."],
    "ambiguous": [
        "We are investigating your claim that we issued a refund of ₹749.",
        "The merchant is checking your refund of ₹749.",
        "Refund initiated for ₹749 is an example of a notification.",
        "Refund of ₹749 initiated — is this what your screen says?",
        "Your refund of ₹749 awaits approval."],
    "purchase": [
        "₹749 paid successfully. Read our refund policy here.",
        "Payment accepted — ₹749. Returns allowed within 3 days.",
        "We've dispatched your order worth ₹749.",
        "Your account was debited by ₹749 at the store."],
    "promotion": [
        "Renew now and receive a ₹749 voucher.",
        "Shop with us for cashback of ₹749.",
        "Save ₹749 on your first trip. Instant refund guaranteed."],
    "return": [
        "Reverse pickup booked for your ₹749 order.",
        "We've received your return for inspection. Value ₹749.",
        "Return approved. Please pack the item worth ₹749."],
    "rejected": [
        "We tried to refund ₹749 but the transfer failed.",
        "We were unable to return ₹749 to your original account.",
        "Your refund of ₹749 has been rejected by the issuer.",
        "The refund of ₹749 was initiated but subsequently rescinded."],
    "reversal": [
        "UPI reversal completed for ₹749.",
        "Your bank reversed the disputed payment of ₹749.",
        "The ₹749 authorisation has been reversed."],
    "expected": [
        "₹749 will be sent to the source account on Monday.",
        "We plan to refund ₹749 in the next billing cycle.",
        "Your reimbursement of ₹749 is scheduled for Friday.",
        "We will refund ₹749 when your parcel reaches us."],
    "credited": [
        "Account credited with ₹749 by NEFT. UTR 762384029",
        "Bank notification: refund ₹749 credited to Visa ending 4533.",
        "₹749 refund received in your wallet.",
        "Credit of ₹749 posted to your savings account."],
}

# Third regression batch. Its first evaluation informed the reported-speech guard.
REGRESSION = {
    "issued": [
        "We issued a refund of ₹749 to your original card.",
        "Your refund of ₹749 was processed earlier today.",
        "The refund of ₹749 has been initiated by the merchant.",
        "Hi! We have processed your refund of ₹749.",
        "We have sent ₹749 back to your bank.",
        "Your ₹749 refund is on its way to the source.",
        "INR 749 has been refunded for the missing item.",
        "Refund confirmation: ₹749 has been returned to your card.",
        "We refunded ₹749 for the service interruption.",
        "The store has issued your refund of ₹749. Check your statement in 5 days."],
    "rejected": [
        "We did not process a refund of ₹749.",
        "The reimbursement for ₹749 was declined.",
        "Refund of ₹749 has been issued in error and revoked.",
        "Your refund attempt for ₹749 failed at the bank."],
    "ambiguous": [
        "If we have refunded ₹749 you can ignore this email.",
        "Please confirm whether a refund of ₹749 has been issued.",
        "The status of the ₹749 refund is pending.",
        "Did you receive the refund of ₹749?",
        "The customer reported that we issued a refund of ₹749."],
    "purchase": ["Transaction successful — paid ₹749 by UPI.", "Order dispatched. Total paid ₹749.", "Purchase receipt for ₹749 attached."],
    "return": ["Pickup of your return valued at ₹749 booked.", "Return request accepted for the ₹749 product.", "Return in transit. Invoice total ₹749."],
    "reversal": ["Your ₹749 transaction was reversed successfully.", "Debit reversal processed today for ₹749.", "Reversal notification: ₹749."],
    "credited": ["Refund credited to bank account for ₹749.", "Your payment card was credited ₹749 today.", "₹749 received as a bank credit."],
    "promotion": ["Earn up to ₹749 for inviting friends.", "Special offer — spend ₹749 and save.", "Sign up now for ₹749 in rewards."],
    "expected": ["We will reimburse ₹749 in two working days.", "Your ₹749 refund is scheduled for next week.", "We shall send ₹749 back soon."],
}

def evaluate_suites():
    return [run(cases) for cases in (CASES, AUDIT, REGRESSION)]


if __name__ == "__main__":
    for result in evaluate_suites():
        print(result)
