# Error Codes
Last updated: May 2026

Internal reference for support and operations.

## E-101 Address not found
The delivery address could not be verified. Ask the customer to confirm the address.

## E-402 Payment declined
The payment provider declined the card. Ask the customer to try another payment method.

## E-409 Duplicate order
Two identical orders were placed within 60 seconds. Cancel the later one after confirming with the customer.

## E-503 Inventory sync delayed
Stock levels have not updated for more than 15 minutes. Orders may be accepted for items that are sold out.

## E-610 Refund exceeds order amount
A refund was entered for more than the customer paid. Correct the amount and resubmit.

## E-615 Refund outside window
A refund was requested more than 30 days after delivery. It needs an exception approval under Refund Policy, section 2.4.
