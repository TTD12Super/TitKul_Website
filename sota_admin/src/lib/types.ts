export interface AdminUser {
  id: number;
  username: string;
  role: number;
  ten?: string;
  email?: string;
  dienthoai?: string;
  diachi?: string;
  gioitinh?: number;
  ngaysinh?: number;
  avatar?: string;
  hienthi?: number;
}

export interface SidebarNode {
  key: string;
  label: string;
  kind: "link" | "group";
  module: string;
  type?: string;
  api?: string;
  children?: SidebarNode[];
}

export interface RuntimeFlags {
  product_import_enabled: boolean;
  product_export_enabled: boolean;
  site_settings_write_enabled: boolean;
  language_tools_enabled: boolean;
  language_compile_enabled: boolean;
  elfinder_enabled: boolean;
  ai_configured: boolean;
  smtp_configured: boolean;
  [key: string]: boolean;
}

export interface GallerySubConfig {
  title_main_photo: string;
  title_sub_photo?: string;
  number_photo?: number;
  images_photo?: boolean;
  avatar_photo?: boolean;
  tieude_photo?: boolean;
  video_photo?: boolean;
  video_label?: string;
  file_photo?: boolean;
  file_type_photo?: string;
  width_photo?: number;
  height_photo?: number;
  thumb_photo?: string;
}

export interface ContentTypeConfig {
  title_main: string;
  bucket: string;
  api_base: string;
  gallery_api?: string;
  catalog_list_api?: string;
  dropdown?: boolean;
  list?: boolean;
  cat?: boolean;
  item?: boolean;
  sub?: boolean;
  brand?: boolean;
  slug?: boolean;
  copy?: boolean;
  copy_image?: boolean;
  images?: boolean;
  icon?: boolean;
  show_images?: boolean;
  ma?: boolean;
  gia?: boolean;
  giamoi?: boolean;
  giakm?: boolean;
  motangan?: boolean;
  mota?: boolean;
  mota_cke?: boolean;
  noidung?: boolean;
  noidung_cke?: boolean;
  seo?: boolean;
  video?: boolean;
  link?: boolean;
  diachi?: boolean;
  nghenghiep?: boolean;
  danhgia?: boolean;
  /** News / case study can be published to several public websites. */
  sites?: boolean;
  allowed_sites?: string[];
  /** Per-website HDSD collections (guide-main / guide-mamnon / guide-phothong). */
  guide?: boolean;
  guide_site?: string;
  guide_products?: Array<{ key: string; label: string }>;
  guide_audiences?: string[];
  file_bucket?: string;
  check?: Record<string, string>;
  width?: number;
  height?: number;
  thumb?: string;
  gallery?: Record<string, GallerySubConfig>;
  title_main_list?: string;
  images_list?: boolean;
  slug_list?: boolean;
  mota_list?: boolean;
  noidung_list?: boolean;
  seo_list?: boolean;
  check_list?: Record<string, string>;
  title_main_cat?: string;
  images_cat?: boolean;
  slug_cat?: boolean;
  mota_cat?: boolean;
  noidung_cat?: boolean;
  seo_cat?: boolean;
  check_cat?: Record<string, string>;
  title_main_item?: string;
  images_item?: boolean;
  slug_item?: boolean;
  mota_item?: boolean;
  seo_item?: boolean;
  check_item?: Record<string, string>;
  title_main_sub?: string;
  images_sub?: boolean;
  slug_sub?: boolean;
  mota_sub?: boolean;
  seo_sub?: boolean;
  check_sub?: Record<string, string>;
  [key: string]: unknown;
}

export interface ModuleConfigPayload {
  version: string;
  languages: {
    default: string;
    active: Record<string, string>;
    items: Array<{ code: string; label: string }>;
  };
  auth_model: {
    mode: string;
    required_role: number;
    permission_groups_enabled: boolean;
  };
  runtime_flags: RuntimeFlags;
  public_sites?: Array<{ code: string; label: string }>;
  media: {
    thumb_endpoint_template: string;
    upload_endpoint: string;
    list_endpoint: string;
    delete_endpoint_template: string;
    public_thumb_buckets: string[];
    private_thumb_buckets: string[];
  };
  modules: {
    product: Record<string, ContentTypeConfig>;
    news: Record<string, ContentTypeConfig>;
    static: Record<string, Record<string, unknown>>;
    seopage: {
      bucket: string;
      api_base: string;
      width: number;
      height: number;
      thumb: string;
      pages: Record<string, string>;
    };
    photo_static: Record<string, Record<string, unknown>>;
    photo_multi: Record<string, Record<string, unknown>>;
    inbox: {
      contact: {
        api_base: string;
        file_bucket: string;
        default_type: string;
        types: Record<string, Record<string, unknown>>;
      };
      newsletter: {
        api_base: string;
        send_email_endpoint: string;
        export_excel_endpoint: string;
        acknowledge_endpoint_template: string;
        file_bucket: string;
        types: Record<string, Record<string, unknown>>;
      };
    };
    setting: {
      title_main: string;
      api_base: string;
      core_fields: string[];
      fields: Record<string, boolean>;
    };
    places: {
      active: boolean;
      placesship: boolean;
      lookup_endpoint: string;
      levels: Record<
        string,
        {
          title_main: string;
          level: number;
          parent?: string;
          parent_field?: string;
          shipping_fee?: boolean;
          api_base: string;
        }
      >;
    };
    orders: Record<string, unknown>;
    onesignal: Record<string, unknown>;
    social: Record<string, unknown>;
    users: Record<string, unknown>;
    integrations: Record<string, unknown>;
  };
  sidebar: SidebarNode[];
}

export interface NotificationCounts {
  total: number;
  contact: number;
  quote: number;
  order: number;
  newsletter: Record<string, number>;
}

export interface DashboardSummary {
  online: number;
  visits: {
    today: number;
    yesterday: number;
    week: number;
    month: number;
    total: number;
  };
  consultation: { unread: number; total: number; latest: Array<Record<string, unknown>> };
  training: { unread: number; total: number; latest: Array<Record<string, unknown>> };
  contact: { unread: number; total: number; latest: Array<Record<string, unknown>> };
  orders: { pending: number; total: number };
  qr_links: Record<
    string,
    { preview_url: string; download_url: string; target_path: string }
  >;
}

export interface SocialCapability {
  platform: string;
  configured: boolean;
  oauth_supported: boolean;
  manual_share_only: boolean;
  password_login_supported: boolean;
  can_publish_text: boolean;
  can_publish_image: boolean;
  can_publish_video: boolean;
  can_upload_draft: boolean;
  can_poll_status: boolean;
  can_list_posts: boolean;
  can_edit_post: boolean;
  can_delete_post: boolean;
  delete_mode: string;
  audit_approved?: boolean;
  verified_media_prefixes?: string[];
  required_scopes: string[];
  granted_scopes: string[];
  warnings: string[];
  notes: string[];
}

export interface SocialAccount {
  id: number;
  platform: "zalo_oa" | "facebook_page" | "tiktok";
  external_account_id: string;
  display_name: string;
  status: string;
  granted_scopes: string[];
  has_access_token: boolean;
  has_refresh_token: boolean;
  access_token_expires_at: string | null;
  refresh_token_expires_at: string | null;
  token_key_version: number;
  capabilities: Record<string, unknown>;
  last_checked_at: string | null;
  last_error_code: string | null;
  is_active: boolean;
}

export interface SocialMediaRef {
  media_id?: string;
  bucket: string;
  filename: string;
  path?: string;
  media_kind: "image" | "video";
  mime_type?: string;
  size_bytes?: number;
  width?: number | null;
  height?: number | null;
  duration_sec?: number | null;
  video_codec?: string | null;
  role?: "attachment" | "video_cover" | null;
  alt_text?: string | null;
  caption?: string | null;
}

export interface SocialTargetActiveJob {
  job_id: number;
  job_type: string;
  state: string;
  available_at: string | null;
}

export interface SocialTargetSyncSummary {
  synced_at: string | null;
  outcome: "updated" | "unchanged" | "remote_deleted";
  changed_fields: string[];
  unverified_fields: string[];
}

export interface SocialTarget {
  id: number;
  post_id: number;
  platform: "zalo_personal" | "zalo_oa" | "facebook_page" | "tiktok";
  social_account_id: number;
  account_display_name?: string | null;
  account_external_id?: string | null;
  account_status?: string | null;
  platform_payload: Record<string, unknown>;
  state: string;
  external_post_id: string | null;
  external_url: string | null;
  provider_publish_id: string | null;
  published_at: string | null;
  manually_shared_at: string | null;
  manually_shared_by: string | null;
  attempt_count: number;
  last_error_code: string | null;
  last_error_message: string | null;
  target_version?: number;
  last_synced_at?: string | null;
  remote_deleted_at?: string | null;
  last_sync_summary?: SocialTargetSyncSummary | null;
  created_at?: string | null;
  updated_at: string | null;
  post_title?: string | null;
  post_body_text?: string;
  post_body_preview?: string;
  post_state?: string;
  post_media?: SocialMediaRef[];
  post_scheduled_at?: string | null;
  post_scheduled_timezone?: string | null;
  post_created_at?: string | null;
  active_job?: SocialTargetActiveJob | null;
  can_remote_edit?: boolean;
  can_remote_delete?: boolean;
  delete_mode?: string;
}

export interface SocialPost {
  id: number;
  title: string | null;
  body_text: string;
  media: SocialMediaRef[];
  state: string;
  scheduled_at: string | null;
  scheduled_timezone: string | null;
  created_at: string | null;
  updated_at: string | null;
  targets: SocialTarget[];
}
