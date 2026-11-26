-- Update the built-in product announcement in existing installations.
-- Other announcements and all project/media records are unchanged.
UPDATE "announcements"
SET "description" = 'Make content about ContentSuite and get hosted Pro for free while participating as an approved creator. Your audience gets 20% off their first three months. No cash payments or referral commissions.'
WHERE "id" = 'creator-program-2026-10'
  AND "title" = 'The creator program is open'
  AND "href" = '/affiliate';
