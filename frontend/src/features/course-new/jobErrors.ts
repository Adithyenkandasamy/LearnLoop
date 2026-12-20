export const FRIENDLY_ERROR_BY_CODE: Record<string, string> = {
  youtube_api_key_missing:
    'YouTube API key is not configured on the server. Set YOUTUBE_API_KEY in backend/.env to fetch video metadata.',
  youtube_video_private: 'This video is private and cannot be imported.',
  youtube_video_deleted: 'This video appears to be deleted or unavailable.',
  youtube_video_region_blocked: 'This video is blocked in the server region.',
  youtube_video_live: 'Live streams cannot be scheduled until the broadcast ends.',
  youtube_video_age_restricted:
    'This video is age-restricted and cannot be accessed through the public API.',
  youtube_playlist_not_found: 'This playlist could not be found or is private.',
  youtube_quota_exceeded:
    'YouTube API quota has been exceeded on the server. Please try again later.',
  youtube_timeout:
    'YouTube metadata request timed out. Please check your network and retry.',
  youtube_api_error:
    'Could not fetch metadata from YouTube right now. Please try again.',
  llm_api_key_missing:
    'No API key is configured for the active LLM provider. Set GEMINI_API_KEY in backend/.env and retry.',
  llm_video_provider_required:
    'Automatic YouTube video analysis requires LLM_PROVIDER=gemini with a valid GEMINI_API_KEY.',
  llm_video_unsupported:
    'Gemini could not analyze this video URL directly, and no transcript/audio fallback succeeded. Upload an SRT/VTT/plain-text transcript to build this course.',
  llm_video_offset_exceeded:
    'This video exceeds Gemini’s 16:39:59 (59,999s) YouTube URL offset limit, and no transcript fallback was available. Upload an SRT/VTT/plain-text transcript or choose a shorter video.',
  unofficial_transcripts_disabled:
    'Automatic YouTube transcript fetching is disabled by default (ENABLE_UNOFFICIAL_TRANSCRIPTS=false). Upload an SRT/VTT/plain-text transcript instead.',
  llm_video_inaccessible:
    'Gemini could not access this video. It may be private, age-restricted, or region-locked.',
  llm_auth_failed:
    'Gemini rejected the configured API key or permissions. Verify GEMINI_API_KEY in backend/.env.',
  llm_model_not_found:
    'The configured Gemini model was not found or is unavailable for your API key.',
  llm_connection_error:
    'Could not reach the Gemini API. Check server network connectivity and retry.',
  llm_high_demand:
    'Gemini is temporarily experiencing high demand (HTTP 503). Wait a moment and click Retry.',
  llm_rate_limited:
    'Rate limit reached for the AI provider (HTTP 429). Wait a minute and click Retry.',
  llm_timeout: 'The AI analysis request timed out. Click Retry to resume from the last checkpoint.',
  max_retries_exceeded:
    'This job exceeded maximum automatic retry attempts. Click Retry to start again.',
  pipeline_error:
    'Course analysis encountered an unexpected error. Click Retry to resume from checkpoint.',
  persist_error:
    'Analysis finished, but saving the generated course failed. Click Retry to recover.',
};

export function resolveFriendlyError(
  code: string | null | undefined,
  fallback: string | null | undefined,
  defaultMessage = 'Something went wrong. Please try again.',
): string {
  if (code && FRIENDLY_ERROR_BY_CODE[code]) {
    return FRIENDLY_ERROR_BY_CODE[code];
  }
  return fallback || defaultMessage;
}
