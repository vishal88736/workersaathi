"""Collect and confirm facts for a missing-pay message."""

import re
from decimal import Decimal


class PayIntake:
    def __init__(self):
        self.amount = None
        self.period = ""
        self.complete = False
        self.hindi = False
        self.draft = ""

    def respond(self, message: str) -> str:
        message = message.strip()
        self.hindi |= bool(re.search(r"[\u0900-\u097f]|\b(?:rupaye|salary mein|nahi|haan|mahine)\b", message, re.I))
        if self.complete:
            return self.reply("Your draft is ready above.", "आपका ड्राफ़्ट ऊपर है।")
        if not message:
            return self.reply("Please speak or type an answer.", "कृपया बोलें या जवाब लिखें।")
        edit = re.match(r"(?:change period to|अवधि बदलें)\s+(.+)", message, re.I)
        if self.amount is not None and (edit or not self.period):
            self.period = (edit[1] if edit else message)[:160]
            return self.confirm()
        if self.period and message.casefold().strip(" .!,?।") in {
            "yes", "yes that's correct", "yes that’s correct", "correct", "confirm",
            "haan", "हाँ", "हां", "सही है", "ji haan",
        }:
            self.complete = True
            amount = self.formatted_amount()
            self.draft = self.reply(
                f"Hello, I’m writing about my pay for {self.period}. I received ₹{amount} less than expected. "
                "Please review the payment and share a written breakdown and when the difference can be paid. Thank you.",
                f"नमस्ते, {self.period} के भुगतान में मुझे ₹{amount} कम मिले हैं। "
                "कृपया भुगतान की जाँच करें और लिखकर बताएं कि बाकी रकम कब मिलेगी। धन्यवाद।",
            )
            return self.reply(
                "Ask the person who handles your pay for a written breakdown. Keep your payslip and payment messages. Your draft is ready.",
                "भुगतान संभालने वाले व्यक्ति से लिखित विवरण माँगें। अपनी वेतन पर्ची और भुगतान संदेश रखें। आपका ड्राफ़्ट तैयार है।",
            )
        numbers = re.findall(r"(?<![\w.\-])\d+(?:,\d+)*(?:\.\d{1,2})?(?![\d.])", message)
        if self.period and len(numbers) == 2 and re.search(r"\d\s*[, ]\s*(?:not|नहीं)\s*₹?\s*\d", message, re.I):
            numbers = numbers[:1]
        amounts = {Decimal(number.replace(",", "")) for number in numbers}
        if len(amounts) == 1 and 0 < next(iter(amounts)) < 100000000:
            self.amount = amounts.pop()
            if self.period:
                return self.confirm()
            return self.reply(
                "Which pay period was this for? Say or type the week or month.",
                "यह किस हफ़्ते या महीने का भुगतान था?",
            )
        if self.amount is None or amounts:
            return self.reply("Please give one amount in rupees.", "कृपया रुपये में सिर्फ़ एक रकम बताएं।")
        return self.reply(
            "Say yes if both details are right. To correct the amount, give the right amount. "
            "For a period correction, say ‘change period to’ and the new period.",
            "अगर दोनों बातें सही हैं, तो हाँ कहें। रकम बदलने के लिए सही रकम बताएं। "
            "अवधि बदलने के लिए ‘अवधि बदलें’ कहकर नई अवधि बताएं।",
        )

    def reply(self, english: str, hindi: str) -> str:
        return hindi if self.hindi else english

    def formatted_amount(self) -> str:
        return format(self.amount, ",.2f").removesuffix(".00")

    def confirm(self) -> str:
        amount = self.formatted_amount()
        return self.reply(
            f"I heard ₹{amount} missing for {self.period}. Is that right?",
            f"मैंने सुना कि {self.period} के भुगतान में ₹{amount} कम मिले। क्या यह सही है?",
        )
