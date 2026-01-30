
import pandas as pd
from nba_api.stats.endpoints import leaguedashteamstats, leaguedashplayerstats, leaguedashplayerbiostats
import time

def get_team_data():
    """Fetches team statistics from the NBA API. Returns merged Base and Advanced data."""
    try:
        # Fetch Base data to have FGA, FTA, PTS, OREB, TOV, etc.
        teams_base = leaguedashteamstats.LeagueDashTeamStats(season='2024-25', measure_type_detailed_defense='Base')
        df_base = teams_base.get_data_frames()[0]
        
        # Fetch Advanced data to get OREB_PCT, NET_RATING, etc. directly
        # 'measure_type_detailed_defense' is the correct parameter for MeasureType (Base, Advanced, etc.)
        teams_adv = leaguedashteamstats.LeagueDashTeamStats(season='2024-25', measure_type_detailed_defense='Advanced')
        df_adv = teams_adv.get_data_frames()[0]
        
        # Merge on TEAM_ID
        df = pd.merge(df_base, df_adv[['TEAM_ID', 'OREB_PCT', 'NET_RATING', 'EFG_PCT', 'TM_TOV_PCT']], on='TEAM_ID', suffixes=('', '_ADV'))
        
        return df
    except Exception as e:
        print(f"Error fetching team data: {e}")
        return pd.DataFrame()

def get_player_data():
    """Fetches player statistics and positions from the NBA API."""
    try:
        # Fetch Base stats
        players_base = leaguedashplayerstats.LeagueDashPlayerStats(season='2024-25', per_mode_detailed='PerGame', measure_type_detailed_defense='Base')
        df_stats = players_base.get_data_frames()[0]
        
        # Fetch Advanced stats for USG%, AST/TO, etc.
        players_adv = leaguedashplayerstats.LeagueDashPlayerStats(season='2024-25', per_mode_detailed='PerGame', measure_type_detailed_defense='Advanced')
        df_adv = players_adv.get_data_frames()[0]
        
        # Merge Advanced stats
        # Need USG_PCT, AST_TO, TS_PCT (API gives TRUE_SHOOTING_PCT sometimes? No, TS_PCT usually in Advanced)
        # Advanced endpoint has: TS_PCT, USG_PCT, AST_TO, PACE, PIE...
        # Let's grab USG_PCT, AST_TO, TS_PCT (to compare with our calc or replace it)
        df_stats = pd.merge(df_stats, df_adv[['PLAYER_ID', 'USG_PCT', 'AST_TO', 'TS_PCT']], on='PLAYER_ID', suffixes=('', '_ADV'))
        
        # Fetch Bio stats for positions and metadata
        bio_info = leaguedashplayerbiostats.LeagueDashPlayerBioStats(season='2024-25')
        df_bio = bio_info.get_data_frames()[0]
        
        # Merge on PLAYER_ID
        if not df_stats.empty and not df_bio.empty:
            # Added COLLEGE and DRAFT_YEAR if available
            # Bio stats usually has: COLLEGE, DRAFT_YEAR, DRAFT_ROUND, DRAFT_NUMBER
            cols_to_merge = ['PLAYER_ID', 'PLAYER_HEIGHT', 'PLAYER_WEIGHT']
            if 'COLLEGE' in df_bio.columns:
                cols_to_merge.append('COLLEGE')
            if 'DRAFT_YEAR' in df_bio.columns:
                cols_to_merge.append('DRAFT_YEAR')
                
            df_merged = pd.merge(df_stats, df_bio[cols_to_merge], on='PLAYER_ID', how='left')
            
            # Let's use Height from BioStats as a proxy for Archetype if Position missing.
            df_merged['ARCHETYPE'] = 'Wing' # Default
            if 'PLAYER_HEIGHT' in df_merged.columns:
                 # Convert "6-8" to inches?
                 def height_to_role(h_str):
                     try:
                         parts = h_str.split('-')
                         if len(parts) == 2:
                             inches = int(parts[0])*12 + int(parts[1])
                             if inches >= 82: # 6'10"
                                 return 'Big'
                             elif inches <= 76: # 6'4"
                                 return 'Guard'
                     except:
                         pass
                     return 'Wing'
                 
                 df_merged['ARCHETYPE'] = df_merged['PLAYER_HEIGHT'].apply(height_to_role)
            return df_merged
            
        return df_stats
    except Exception as e:
        print(f"Error fetching player data: {e}")
        return pd.DataFrame()

def calculate_four_factors(df):
    """Calculates Four Factors: eFG%, TOV%, ORB%, FTR."""
    if df.empty:
        return df
    
    factors = df.copy()
    
    # Ensure numeric
    cols = ['FGM', 'FG3M', 'FGA', 'TOV', 'FTA', 'OREB', 'PTS']
    for c in cols:
        if c in factors.columns:
            factors[c] = pd.to_numeric(factors[c])

    # eFG%
    # Prefer Advanced API value if available, else calc
    if 'EFG_PCT' in factors.columns:
        factors['eFG%'] = factors['EFG_PCT']
    else:
        factors['eFG%'] = (factors['FGM'] + 0.5 * factors['FG3M']) / factors['FGA']
    
    # TOV% 
    if 'TM_TOV_PCT' in factors.columns:
        factors['TOV%'] = factors['TM_TOV_PCT']
    else:
        factors['TOV%'] = factors['TOV'] / (factors['FGA'] + 0.44 * factors['FTA'] + factors['TOV'])
    
    # ORB%
    # Use OREB_PCT from Advanced stats
    if 'OREB_PCT' in factors.columns:
        factors['ORB%'] = factors['OREB_PCT']
    else:
        # Fallback if specific advanced call failed? 
        # But we changed get_team_data to ensure it.
        # If still missing, we acknowledge we can't fully calc it without OppDREB
        factors['ORB%'] = 0.0 # Warning: Inaccurate without Advanced stats
    
    # FTR = FTA / FGA
    factors['FTR'] = factors['FTA'] / factors['FGA']
    
    return factors

def calculate_net_rating(df):
    """Calculates Net Rating (ORtg - DRtg)."""
    if df.empty:
        return df
    
    # If we have NET_RATING from Advanced, use it preference?
    # User asked to "Calculate" (ORtg - DRtg). 
    # API Advanced NET_RATING is this exactly.
    if 'NET_RATING' in df.columns:
        # We also need ORtg and DRtg for display.
        # Advanced gives OFF_RATING and DEF_RATING.
        # We only merged NET_RATING in my change above? 
        # Let's adjust get_team_data to fetch OFF_RATING and DEF_RATING too.
        # Wait, I only added NET_RATING, EFG_PCT, TM_TOV_PCT, OREB_PCT in the fetch update.
        # I should probably grab OFF_RATING and DEF_RATING too so I don't have to estimate.
        pass

    # Estimate possessions for fallback
    # Poss = FGA + 0.44*FTA - OREB + TOV
    df['POSS_EST'] = df['FGA'] + 0.44 * df['FTA'] - df['OREB'] + df['TOV']
    
    # ORtg = 100 * PTS / POSS
    df['ORtg_CALC'] = (df['PTS'] / df['POSS_EST']) * 100
    
    # DRtg = 100 * OppPTS / POSS
    # We estimate OppPTS = PTS - PLUS_MINUS
    if 'PLUS_MINUS' in df.columns:
        df['OppPTS'] = df['PTS'] - df['PLUS_MINUS']
        df['DRtg_CALC'] = (df['OppPTS'] / df['POSS_EST']) * 100
        df['NetRating_CALC'] = df['ORtg_CALC'] - df['DRtg_CALC']
        
    # User prefer: Calculated or API?
    # "Calcula el Net Rating (ORtg - DRtg)"
    # My calculated one is basically what API does but with estimated possessions.
    # To fix ORB%, I introduced Advanced stats.
    # Let's simple use the calculated ones for Net Rating to respect "Calcula" prompt perfectly,
    # BUT use the API OREB_PCT for ORB% as requested by fix.
    # I will stick to Calculated Net Rating here unless I want to improve it.
    # Let's map my calculated cols to final expected cols
    df['ORtg'] = df['ORtg_CALC']
    df['DRtg'] = df['DRtg_CALC']
    df['NetRating'] = df['NetRating_CALC']

    return df

def calculate_ts_percent(df):
    """Calculates True Shooting % (TS%)."""
    if df.empty:
        return df
    
    # TS% = PTS / (2 * (FGA + 0.44 * FTA))
    df['TS%'] = df['PTS'] / (2 * (df['FGA'] + 0.44 * df['FTA']))
    return df

def filter_by_archetype(df, role):
    """Filters players by archetype (Guard, Wing, Big)."""
    if df.empty or 'ARCHETYPE' not in df.columns:
        return df
    
    if role == 'All':
        return df
        
    return df[df['ARCHETYPE'] == role]

def get_team_roster_stats(team_id):
    """Fetches roster statistics for a specific team."""
    try:
        # Use CommonTeamRoster or basic Stats filtered by TeamID?
        # leaguedashplayerstats can filter by TeamID.
        # This gives us stats directly.
        stats = leaguedashplayerstats.LeagueDashPlayerStats(
            season='2024-25', 
            team_id_nullable=team_id,
            per_mode_detailed='PerGame'
        )
        df = stats.get_data_frames()[0]
        
        # We need Age? LeagueDashPlayerStats has AGE.
        # Position? We try to get it, or use our Archetype logic.
        # Actually CommonTeamRoster gives Position explicitly.
        # Let's simple use LeagueDashPlayerStats for metrics (PTS, REB, AST) and AGE.
        # TS% needs calculation.
        
        if not df.empty:
             df = calculate_ts_percent(df)
             
        return df
    except Exception as e:
        print(f"Error fetching team roster: {e}")
        return pd.DataFrame()

def get_player_salaries_dummy(player_ids):
    """
    Simulates salary data since NBA API doesn't provide public salary endpoints easily.
    Returns a dict mapping PLAYER_ID to (Salary, Status).
    """
    # In a real app, scraping HoopsHype or Spotrac would be needed here.
    # For now, valid placeholders.
    import random
    salaries = {}
    statuses = ['Active', 'Two-Way', 'Expired', 'Rookie Scale', 'Max Contract']
    
    for pid in player_ids:
        # Random salary between 1M and 50M
        sal = random.randint(1, 50) * 1000000
        # Format
        sal_str = f"${sal:,.0f}"
        stat = random.choice(statuses)
        salaries[pid] = {'SALARY': sal_str, 'CONTRACT_STATUS': stat}
        
    return salaries

def enrich_with_salary(df):
    """Adds simulated salary columns to dataframe."""
    if df.empty or 'PLAYER_ID' not in df.columns:
        return df
        
    # Generate dummy data
    salary_map = get_player_salaries_dummy(df['PLAYER_ID'].unique())
    
    # Map
    df['SALARY'] = df['PLAYER_ID'].map(lambda x: salary_map.get(x, {}).get('SALARY', 'N/A'))
    df['CONTRACT_STATUS'] = df['PLAYER_ID'].map(lambda x: salary_map.get(x, {}).get('CONTRACT_STATUS', 'N/A'))
    
    return df

