CREATE SCHEMA "sensitive";
--> statement-breakpoint
CREATE TABLE "sensitive"."anti_fraud" (
	"id" bigint PRIMARY KEY GENERATED ALWAYS AS IDENTITY (sequence name "anti_fraud_id_seq" INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START WITH 1 CACHE 1),
	"hash" varchar(64) NOT NULL,
	"recorded_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "anti_fraud_hash_unique" UNIQUE("hash")
);
--> statement-breakpoint
ALTER TABLE "sensitive"."anti_fraud" ENABLE ROW LEVEL SECURITY;
--> statement-breakpoint
CREATE FUNCTION "sensitive"."anti_fraud_reject_mutation"() RETURNS trigger AS $$
BEGIN
	RAISE EXCEPTION 'sensitive.anti_fraud is append-only';
END;
$$ LANGUAGE plpgsql;
--> statement-breakpoint
CREATE TRIGGER "anti_fraud_no_update" BEFORE UPDATE ON "sensitive"."anti_fraud" FOR EACH ROW EXECUTE FUNCTION "sensitive"."anti_fraud_reject_mutation"();
--> statement-breakpoint
CREATE TRIGGER "anti_fraud_no_delete" BEFORE DELETE ON "sensitive"."anti_fraud" FOR EACH ROW EXECUTE FUNCTION "sensitive"."anti_fraud_reject_mutation"();
