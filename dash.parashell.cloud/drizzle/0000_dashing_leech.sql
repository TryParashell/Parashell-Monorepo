CREATE TABLE "authorization_codes" (
	"id" text PRIMARY KEY NOT NULL,
	"code" varchar(128) NOT NULL,
	"workos_id" varchar(255) NOT NULL,
	"access_token" text NOT NULL,
	"code_challenge" text NOT NULL,
	"code_challenge_method" varchar(10) NOT NULL,
	"redirect_uri" text NOT NULL,
	"used" boolean DEFAULT false NOT NULL,
	"expires_at" timestamp with time zone NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "authorization_codes_code_unique" UNIQUE("code")
);
--> statement-breakpoint
CREATE TABLE "stripe_webhook_events" (
	"id" varchar(255) PRIMARY KEY NOT NULL,
	"type" varchar(255) NOT NULL,
	"processed" boolean DEFAULT false NOT NULL,
	"received_at" timestamp with time zone DEFAULT now() NOT NULL,
	"processed_at" timestamp with time zone
);
--> statement-breakpoint
CREATE TABLE "users" (
	"id" text PRIMARY KEY NOT NULL,
	"workos_id" varchar(255) NOT NULL,
	"email" varchar(255) NOT NULL,
	"title" varchar(8),
	"first_name" varchar(255),
	"last_name" varchar(255),
	"profile_picture_url" text,
	"country" varchar(2),
	"onboarding_completed_at" timestamp with time zone,
	"stripe_customer_id" varchar(255),
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "users_workos_id_unique" UNIQUE("workos_id"),
	CONSTRAINT "users_stripe_customer_id_unique" UNIQUE("stripe_customer_id")
);
