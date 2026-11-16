-- 0009 · Private CV storage
--
-- Path convention: {user_id}/{document_id}/{filename}. A user can only touch
-- objects under their own prefix; nothing is public, and the backend only ever
-- hands out short-lived signed URLs.

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('cv-uploads', 'cv-uploads', false, 8388608, array['application/pdf'])
on conflict (id) do update
  set public = false,
      file_size_limit = excluded.file_size_limit,
      allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists cv_uploads_owner_select on storage.objects;
create policy cv_uploads_owner_select on storage.objects
  for select to authenticated
  using (
    bucket_id = 'cv-uploads'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );

drop policy if exists cv_uploads_owner_insert on storage.objects;
create policy cv_uploads_owner_insert on storage.objects
  for insert to authenticated
  with check (
    bucket_id = 'cv-uploads'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );

drop policy if exists cv_uploads_owner_update on storage.objects;
create policy cv_uploads_owner_update on storage.objects
  for update to authenticated
  using (
    bucket_id = 'cv-uploads'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  )
  with check (
    bucket_id = 'cv-uploads'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );

drop policy if exists cv_uploads_owner_delete on storage.objects;
create policy cv_uploads_owner_delete on storage.objects
  for delete to authenticated
  using (
    bucket_id = 'cv-uploads'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );
