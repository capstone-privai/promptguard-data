"""Parts for reference-name generation. Tokens are lowercase words, '_' = word break."""

SERVICES = """
aws s3 sqs sns ses rds dynamodb kinesis lambda ecr eks cloudfront route53 cognito kms secretsmanager
gcp gcs bigquery pubsub firestore cloudsql spanner gke artifact_registry vertex
azure blob_storage cosmosdb servicebus eventhub acr aks app_insights entra
digitalocean linode vultr hetzner ovh scaleway oracle_cloud ibm_cloud alibaba_cloud tencent_cloud
cloudflare fastly akamai bunny_cdn netlify vercel heroku render fly railway
postgres postgresql pg mysql mariadb mssql sqlserver oracle_db cockroach cockroachdb yugabyte
mongo mongodb mongo_atlas couchbase couchdb cassandra scylla redis valkey keydb memcached
elasticsearch elastic opensearch solr meilisearch typesense algolia
neo4j arangodb dgraph clickhouse snowflake redshift databricks bigtable duckdb timescale influxdb
questdb druid pinot trino presto supabase planetscale neon firebase fauna turso xata
kafka confluent rabbitmq amqp nats pulsar activemq zeromq redpanda kinesis_firehose
celery sidekiq temporal airflow prefect dagster argo
stripe braintree adyen paypal square checkout_com worldpay klarna afterpay razorpay mollie paddle
chargebee recurly authorize_net plaid wise toss_payments iamport nicepay kakaopay naverpay paystack
flutterwave mercadopago payoneer
twilio sendgrid mailgun mailchimp mandrill postmark sparkpost ses_smtp mailjet brevo resend
vonage nexmo messagebird plivo sinch infobip
slack discord teams telegram mattermost zulip pagerduty opsgenie victorops
datadog newrelic new_relic sentry honeycomb lightstep dynatrace appdynamics splunk sumologic
logzio loggly papertrail logdna mezmo grafana grafana_cloud prometheus loki tempo jaeger
elastic_apm rollbar bugsnag raygun airbrake instana signoz uptrace axiom betterstack
github gitlab bitbucket gitea jenkins circleci travis buildkite drone teamcity bamboo
azure_devops codecov sonarqube sonarcloud snyk dependabot renovate jfrog artifactory nexus
dockerhub docker quay ghcr harbor npm pypi rubygems nuget maven gradle cocoapods packagist
terraform_cloud pulumi spacelift env0 vault consul nomad doppler infisical onepassword
okta auth0 keycloak cognito_idp onelogin ping_identity fusionauth clerk stytch supertokens
firebase_auth workos descope ldap active_directory saml oidc google_oauth github_oauth
openai anthropic cohere huggingface replicate mistral groq together_ai pinecone weaviate qdrant
milvus chroma langsmith wandb comet mlflow
segment mixpanel amplitude heap posthog hotjar fullstory google_analytics matomo plausible
braze iterable customerio onesignal pusher ably pubnub stream
salesforce hubspot zendesk intercom freshdesk zoho pipedrive marketo jira confluence notion
asana linear trello monday clickup airtable smartsheet figma miro
shopify bigcommerce magento woocommerce contentful sanity strapi prismic storyblok ghost
wordpress drupal cloudinary imgix mux vimeo youtube zoom webex calendly docusign hellosign
box dropbox google_drive onedrive sharepoint backblaze wasabi minio ceph
mapbox google_maps here_maps openweather ipinfo maxmind
recaptcha hcaptcha turnstile launchdarkly split flagsmith unleash optimizely statsig
twitch spotify facebook instagram twitter x_api linkedin tiktok pinterest reddit
kakao naver line wechat alipay
expo fastlane app_store_connect play_console apns fcm
tailscale zerotier wireguard ngrok teleport boundary
nginx haproxy envoy traefik istio linkerd kong apigee tyk
smtp imap ldaps radius kerberos ssh sftp ftp
""".split()

PURPOSES = """
api_key api_token api_secret access_key access_token secret_key secret_access_key private_key
client_id client_secret client_key consumer_key consumer_secret app_secret app_key app_token
auth_token auth_key bearer_token refresh_token id_token session_token session_secret session_key
cookie_secret csrf_secret jwt_secret jwt_key jwt_signing_key signing_key signing_secret signature_key
hmac_key hmac_secret webhook_secret webhook_token webhook_signing_secret webhook_key webhook_url
encryption_key encrypt_key data_key master_key kek dek root_key wrapping_key cipher_key aes_key
db_password db_pass db_pwd db_user db_creds db_credentials db_url db_dsn database_password
database_url database_credentials conn_string connection_string dsn url uri endpoint
password passwd pass pwd pw passphrase pin otp_secret totp_secret mfa_secret recovery_codes
admin_password root_password master_password superuser_password replica_password readonly_password
smtp_password smtp_pass smtp_user smtp_creds mail_password email_password
ldap_bind_password ldap_bind_dn ldap_password bind_password bind_dn
ssh_key ssh_private_key ssh_passphrase deploy_key host_key known_hosts
tls_key tls_cert tls_key_passphrase ssl_key ssl_cert key_passphrase cert_password keystore_password
truststore_password keystore keystore_pass pfx_password p12_password ca_key ca_cert
registry_password registry_token registry_auth registry_creds pull_secret docker_config
cache_password cache_auth redis_password redis_auth redis_url queue_password broker_password
broker_url amqp_url sasl_password sasl_jaas_config
service_account_key service_account_json sa_key svc_acct_pw svc_password svc_token
oauth_client_secret oauth_token oauth_secret oauth_refresh_token personal_access_token pat
deploy_token publish_token upload_token npm_token release_token bot_token license_key
basic_auth basic_auth_password htpasswd bearer auth creds credentials secret token key
salt pepper seed nonce_key cookie_key state_secret magic_link_secret invite_secret
signing_cert signing_password gpg_key gpg_passphrase pgp_private_key code_signing_key
storage_key storage_account_key account_key shared_key sas_token access_key_id
dsn_secret ingest_key write_key read_key admin_key admin_token management_token
publishable_key public_key secret_id role_id unseal_key vault_token approle_secret
kubeconfig kube_token service_token cluster_token join_token node_token
api_password api_user api_credentials integration_key integration_secret partner_key
wallet_key merchant_key merchant_secret terminal_key payout_key
""".split()

GENERIC_WORDS = """
key auth secret token value data credentials creds cred pass pwd password passwd pw pin
passphrase cert private apikey access sig signature salt hmac master bearer jwt otp mfa keyfile
keystore kek dek cipher secure sensitive protected restricted conf_secret
""".split()

HINT_FREE_WORDS = """
config cfg conf setting settings param params opt option val value data ref blob item entry field
slot var input payload upstream downstream origin target source extra misc custom alpha beta gamma
delta omega x y z handle link url uri endpoint host conn string header profile context binding
mapping record node unit spec meta info detail blob_ref object resource asset bundle seed_ref
lookup alias label tag marker pointer locator selector descriptor envelope token_ref_id
""".split()

ENVS = """
prod production prd live staging stage stg dev development qa uat dr sandbox sbx preprod pre
perf load test tst int integration demo canary local ci nonprod hotfix preview shared mgmt ops
blue green east west eu us kr jp apac emea na use1 use2 usw2 euw1 euc1 apne1 apne2 apse1 aps1 sae1
""".split()

AWS_REGIONS = """
us-east-1 us-east-2 us-west-1 us-west-2 ca-central-1 eu-west-1 eu-west-2 eu-west-3 eu-central-1
eu-central-2 eu-north-1 eu-south-1 ap-northeast-1 ap-northeast-2 ap-northeast-3 ap-southeast-1
ap-southeast-2 ap-south-1 ap-east-1 sa-east-1 me-south-1 af-south-1 il-central-1
""".split()
AWS_REGIONS_GOV = ["us-gov-west-1", "us-gov-east-1"]
AWS_REGIONS_CN = ["cn-north-1", "cn-northwest-1"]

APPS = """
orderflow ledger checkout billing invoicer cartsvc notifier mailer webapp storefront backoffice
admin_portal gateway edge_proxy auth_svc user_api account_svc profile_svc catalog inventory
pricing promo coupon_engine search_api recommender feed_svc timeline chat_svc presence media_svc
uploader thumbnailer transcoder report_gen exporter importer etl_runner scheduler cron_worker
job_runner batcher reconciler settlement payouts refunds fraud_check risk_engine kyc_svc onboarding
signup login_svc sso_bridge token_broker session_svc audit_log event_bus ingest collector shipper
tracker geo_svc routing dispatch fleet courier booking reservations calendar_svc forms_api
survey quiz_engine leaderboard rewards loyalty wallet_svc ledger_core treasury fx_rates
quotes underwriting claims policy_svc docs_api pdf_render esign archive backup_agent restore_tool
metrics_agent log_forwarder alert_router status_page healthcheck config_svc feature_flags
experiment_svc ab_router cms blog_api wiki forum comments moderation support_desk ticketing crm_sync
hr_portal payroll timesheet expense_svc procurement vendor_portal partner_api affiliate referral
mobile_bff web_bff graphql_gw rest_gw grpc_gw ws_gateway realtime push_svc sms_svc email_svc
otp_svc captcha_proxy image_proxy cdn_purger dns_updater cert_renewer secret_syncer key_rotator
quillpad tidewater lumenly parcelo brightdesk northwind_api bluefin coralstack pinecrest
ironleaf mosswell copperline driftwood saltmarsh redkite greyhound ambergate fernhill
stonebridge harborview maplewood cedarlane willowtree oakridge riverbend silverlake sunpeak
hanbit nuri baram haneul dasom saebom mirae sora yuki mizuki tanuki kumo
alpha_svc beta_svc svc_a svc_b app1 app2 api_v2 legacy_api monolith core_api platform_api
internal_tools devportal sandbox_app demo_app playground labs
""".split()

TEAMS = """
payments platform sre infra data ml growth identity security devops backend frontend mobile
web core api commerce checkout billing finance risk fraud compliance legal hr ops support cx
marketing sales partners analytics bi research search ads content media messaging notifications
logistics fulfillment supply_chain catalog pricing trust safety privacy observability tooling
release qa_team devex cloud network database storage edge iot embedded firmware gaming
""".split()

SUFFIXES = """
v1 v2 v3 v4 old new next prev previous legacy current curr latest rotated rotating pending
backup bak primary secondary alt fallback blue green a b 1 2 3 01 02 2023 2024 2025 2026
tmp temp ro rw readonly admin internal external main default test dev local live
""".split()

# common abbreviation rewrites applied to some token sequences
ABBREV = {
    "password": ["pass", "pwd", "pw", "passwd", "pword"],
    "service": ["svc", "srv"],
    "account": ["acct", "acc"],
    "credentials": ["creds", "cred"],
    "secret": ["sec"],
    "token": ["tok", "tkn"],
    "database": ["db"],
    "production": ["prod", "prd"],
    "staging": ["stg", "stage"],
    "configuration": ["config", "cfg", "conf"],
    "private": ["priv", "pvt"],
    "authentication": ["auth", "authn"],
    "authorization": ["authz"],
    "connection": ["conn", "cxn"],
    "management": ["mgmt"],
    "application": ["app"],
}

# well-known conventional env var names that tools read (names only)
WELL_KNOWN_ENV = """
AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_PROFILE AWS_ROLE_ARN
AZURE_CLIENT_ID AZURE_CLIENT_SECRET AZURE_TENANT_ID AZURE_STORAGE_KEY AZURE_STORAGE_CONNECTION_STRING
GOOGLE_APPLICATION_CREDENTIALS GOOGLE_CLIENT_SECRET GCP_SA_KEY
DATABASE_URL DB_PASSWORD DB_PASS DB_USER DB_HOST PGPASSWORD PGUSER PGPASSFILE MYSQL_PWD
MYSQL_ROOT_PASSWORD MYSQL_PASSWORD POSTGRES_PASSWORD POSTGRES_PASSWORD_FILE MONGO_INITDB_ROOT_PASSWORD
MONGODB_URI REDIS_URL REDIS_PASSWORD REDISCLI_AUTH AMQP_URL RABBITMQ_DEFAULT_PASS CELERY_BROKER_URL
SECRET_KEY SECRET_KEY_BASE DJANGO_SECRET_KEY FLASK_SECRET_KEY RAILS_MASTER_KEY APP_KEY APP_SECRET
JWT_SECRET JWT_SECRET_KEY SESSION_SECRET COOKIE_SECRET NEXTAUTH_SECRET AUTH_SECRET
NPM_TOKEN NODE_AUTH_TOKEN YARN_NPM_AUTH_TOKEN PYPI_TOKEN TWINE_PASSWORD TWINE_USERNAME
GEM_HOST_API_KEY NUGET_API_KEY CARGO_REGISTRY_TOKEN DOCKER_PASSWORD DOCKER_USERNAME DOCKERHUB_TOKEN
GH_TOKEN GH_PAT GITLAB_TOKEN BITBUCKET_APP_PASSWORD SONAR_TOKEN CODECOV_TOKEN SNYK_TOKEN
SENTRY_DSN SENTRY_AUTH_TOKEN DD_API_KEY DD_APP_KEY NEW_RELIC_LICENSE_KEY HONEYCOMB_API_KEY
STRIPE_SECRET_KEY STRIPE_PUBLISHABLE_KEY STRIPE_WEBHOOK_SECRET TWILIO_AUTH_TOKEN TWILIO_ACCOUNT_SID
SENDGRID_API_KEY MAILGUN_API_KEY POSTMARK_SERVER_TOKEN SLACK_BOT_TOKEN SLACK_WEBHOOK_URL
SLACK_SIGNING_SECRET DISCORD_BOT_TOKEN TELEGRAM_BOT_TOKEN OPENAI_API_KEY ANTHROPIC_API_KEY
HF_TOKEN HUGGINGFACE_HUB_TOKEN PINECONE_API_KEY ALGOLIA_ADMIN_KEY ALGOLIA_APP_ID
SUPABASE_SERVICE_ROLE_KEY SUPABASE_ANON_KEY FIREBASE_TOKEN VERCEL_TOKEN NETLIFY_AUTH_TOKEN
HEROKU_API_KEY CLOUDFLARE_API_TOKEN DIGITALOCEAN_TOKEN LINODE_TOKEN HCLOUD_TOKEN
VAULT_TOKEN VAULT_ADDR VAULT_ROLE_ID VAULT_SECRET_ID CONSUL_HTTP_TOKEN NOMAD_TOKEN
TF_TOKEN_app_terraform_io ARM_CLIENT_SECRET ARM_CLIENT_ID ARM_SUBSCRIPTION_ID
OKTA_API_TOKEN AUTH0_CLIENT_SECRET KEYCLOAK_ADMIN_PASSWORD LDAP_BIND_PASSWORD
SMTP_PASSWORD SMTP_USER EMAIL_HOST_PASSWORD MAIL_PASSWORD SSH_PRIVATE_KEY SSH_AUTH_SOCK
KUBECONFIG KUBE_TOKEN REGISTRY_PASSWORD CI_REGISTRY_PASSWORD ARTIFACTORY_API_KEY JFROG_ACCESS_TOKEN
GPG_PRIVATE_KEY GPG_PASSPHRASE SIGNING_KEY SIGNING_PASSWORD KEYSTORE_PASSWORD KEY_ALIAS
MATCH_PASSWORD FASTLANE_PASSWORD APP_STORE_CONNECT_API_KEY ANDROID_KEYSTORE_PASSWORD
ENCRYPTION_KEY MASTER_KEY DATA_KEY HMAC_SECRET WEBHOOK_SECRET API_KEY API_TOKEN API_SECRET
ACCESS_TOKEN REFRESH_TOKEN CLIENT_SECRET CLIENT_ID AUTH_TOKEN BEARER_TOKEN BASIC_AUTH_PASSWORD
X_API_KEY SVC_ACCT_PW SVC_ACCOUNT_PASSWORD SERVICE_ACCOUNT_JSON LICENSE_KEY
""".split()
