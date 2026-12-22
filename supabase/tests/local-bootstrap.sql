-- Local simulators only. Never apply as a migration.
create role service_role; create role anon; create role authenticated;
 create schema auth; create schema storage;
 create table auth.users(id uuid primary key,email text,email_confirmed_at timestamptz);
 create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid$$;
 create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);
 create table storage.objects(bucket_id text,name text);
 alter table storage.objects enable row level security;
 grant usage on schema auth,storage to authenticated;
 grant all on storage.objects to authenticated;
 create function storage.foldername(text) returns text[] language sql as $$select string_to_array($1,'/')$$;
 create function storage.allow_only_operation(text) returns boolean language sql as $$select current_setting('storage.operation',true)='storage.'||$1$$;
 create function public.is(int,int,text) returns text language plpgsql as $$
 begin if $1 is distinct from $2 then raise exception '% got % expected %',$3,$1,$2; end if; return $3; end $$;
 create function public.throws_ok(text,text,text,text) returns text language plpgsql as $$
 begin begin execute $1; exception when others then if sqlstate=$2 then return $4; end if; raise; end; raise exception '% unexpectedly allowed',$4; end $$;
