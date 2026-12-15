-- İstinad üçün: layihənin istifadə etdiyi Supabase cədvəlləri.
-- Cədvəllərin artıq varsa, bu faylı işlətmək lazım deyil (IF NOT EXISTS ilə təhlükəsizdir).

create table if not exists public.businesses (
  id uuid primary key default gen_random_uuid(),
  name text,
  telegram_bot_token text,
  is_bot_active boolean default true,
  working_hours text,
  address text,
  menu_url text,
  location_url text,
  latitude double precision,
  longitude double precision,
  custom_style_prompt text default '',
  created_at timestamptz default now()
);

create table if not exists public.menu_items (
  id uuid primary key default gen_random_uuid(),
  business_id uuid references public.businesses(id),
  item_name text not null,
  price numeric default 0,
  ingredients_and_tags text default '',
  is_available boolean default true,
  created_at timestamptz default now()
);

create table if not exists public.takeaway_orders (
  id uuid primary key default gen_random_uuid(),
  business_id uuid references public.businesses(id),
  customer_telegram_id text,
  items_summary text,
  pickup_time text,
  total_price numeric default 0,
  status text default 'new',
  created_at timestamptz default now()
);

create table if not exists public.reservations (
  id uuid primary key default gen_random_uuid(),
  business_id uuid references public.businesses(id),
  customer_telegram_id text,
  customer_name text,
  customer_phone text,
  reservation_date date,
  reservation_time time,
  guest_count int,
  status text default 'confirmed',
  created_at timestamptz default now()
);

create table if not exists public.conversations (
  id uuid primary key default gen_random_uuid(),
  business_id uuid references public.businesses(id),
  customer_telegram_id text,
  messages jsonb default '[]'::jsonb,
  is_human_takeover boolean default false,
  created_at timestamptz default now()
);

create table if not exists public.question_logs (
  id uuid primary key default gen_random_uuid(),
  business_id uuid references public.businesses(id),
  topic text,
  created_at timestamptz default now()
);

-- Backend service_role açarı ilə işləyir:
grant usage on schema public to service_role;
grant all privileges on all tables in schema public to service_role;
grant all privileges on all sequences in schema public to service_role;
