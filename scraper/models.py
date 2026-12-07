from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class ChartEntry(BaseModel):
    rank: int
    previous_rank: Optional[int] = None
    change: str = "="  # e.g. "+3", "-2", "=", "NEW"
    title: str
    artist: str
    artist_id: Optional[str] = None
    track_id: Optional[str] = None
    featured_artists: List[Dict[str, str]] = Field(default_factory=list)
    days_on_chart: int = 0
    peak_rank: int = 0
    peak_count: str = ""
    daily_streams: int = 0
    daily_streams_change: int = 0
    seven_day_streams: int = 0
    seven_day_change: int = 0
    total_streams: int = 0
    spotify_url: Optional[str] = None
    spotify_artist_url: Optional[str] = None
    cover_art_url: Optional[str] = None

class ChartResponse(BaseModel):
    chart_type: str  # "daily" or "weekly"
    country: str
    country_name: str
    flag: str
    updated_at: str
    total_entries: int
    entries: List[ChartEntry]

class ArtistStreamEntry(BaseModel):
    rank: int
    artist_name: str
    artist_id: Optional[str] = None
    total_streams: int
    daily_streams: int
    tracks_count: int
    lead_streams: int
    feat_streams: int
    solo_streams: Optional[int] = 0
    spotify_url: Optional[str] = None

class ListenerEntry(BaseModel):
    rank: int
    artist_name: str
    artist_id: Optional[str] = None
    monthly_listeners: int
    daily_change: int
    peak_rank: int
    peak_listeners: int
    spotify_url: Optional[str] = None

class ArtistSongEntry(BaseModel):
    rank: int
    title: str
    track_id: Optional[str] = None
    total_streams: int
    daily_streams: int
    spotify_url: Optional[str] = None

class ArtistDiscography(BaseModel):
    artist_id: str
    artist_name: str
    spotify_url: str
    summary: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    total_songs: int
    songs: List[ArtistSongEntry]

class CountryTrackStats(BaseModel):
    country_code: str
    country_name: str
    peak_rank: Optional[int] = None
    peak_streams: Optional[int] = None
    total_streams: Optional[int] = None

class TrackBreakdown(BaseModel):
    track_id: str
    title: Optional[str] = None
    artist: Optional[str] = None
    spotify_url: str
    cover_art_url: Optional[str] = None
    total_global_streams: Optional[int] = None
    countries: List[CountryTrackStats] = Field(default_factory=list)
    recent_history: List[Dict[str, Any]] = Field(default_factory=list)

class SpotifyOfficialTrack(BaseModel):
    rank: int
    title: str
    track_id: str
    track_uri: str
    artists: List[str]
    cover_art_url: Optional[str] = None
    peak_rank: Optional[int] = None
    appearances_on_chart: Optional[int] = None
    spotify_url: str

class SpotifyOfficialChart(BaseModel):
    title: str
    alias: str
    date: str
    entity_type: str
    entries: List[Dict[str, Any]]

class LiveUpdateDiff(BaseModel):
    timestamp: str
    chart_type: str
    country: str
    top_climbers: List[Dict[str, Any]] = Field(default_factory=list)
    top_stream_gainers: List[Dict[str, Any]] = Field(default_factory=list)
    new_entries: List[Dict[str, Any]] = Field(default_factory=list)
    total_tracks_tracked: int = 0

class ChartMastersArtist(BaseModel):
    rank: int
    artist: str
    lead_streams: int = 0
    feat_streams: int = 0
    total_streams: int = 0
    tracks_count: Optional[int] = None
    tracks_over_1b: Optional[int] = None
    tracks_over_100m: Optional[int] = None
    tracks_over_10m: Optional[int] = None
    tracks_over_1m: Optional[int] = None
    spotify_url: Optional[str] = None
    is_african: bool = False
    country: Optional[str] = None

class ChartMastersSong(BaseModel):
    rank: int
    artist: str
    song: str
    streams: int
    daily_streams: Optional[int] = None
    release_year: Optional[int] = None
    is_over_100m: bool = True
    is_over_1b: bool = False
    is_african: bool = False


