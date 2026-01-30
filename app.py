
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import utils

# Set page config
st.set_page_config(page_title="NBA Analytics Dashboard", layout="wide")

st.title("NBA Analytics Dashboard")

# Initialize session state for data cache if needed, but Streamlit caches functions well if decorated.
# Since utils isn't decorated with @st.cache_data, we can implement it here or just call direct.
# For better UX, let's cache the data calls.

@st.cache_data
def load_team_data():
    return utils.get_team_data()

@st.cache_data
def load_player_data():
    return utils.get_player_data()

# Fetch Data
st.sidebar.text("Fetching Data...")
try:
    with st.spinner('Loading NBA Data...'):
        team_df = load_team_data()
        player_df = load_player_data()
    st.sidebar.success("Data Loaded!")
except Exception as e:
    st.error(f"Failed to load data: {e}")
    team_df = pd.DataFrame()
    player_df = pd.DataFrame()


# Layout
tab1, tab2 = st.tabs(["Team Audit", "Player Scouting"])

# --- TAB 1: Team Audit ---
with tab1:
    col_header, col_metric = st.columns([3, 1])
    with col_header:
        st.header("Team Audit")
    
    if team_df.empty:
        st.warning("No team data available.")
    else:
        # Calculate Metrics
        team_df = utils.calculate_four_factors(team_df)
        team_df = utils.calculate_net_rating(team_df)
        
        # Display Net Rating as Main Metric for League Average or Top Team?
        # Let's show a selected team's Net rating prominently.
        st.subheader("Team Snapshot")
        selected_team_audit = st.selectbox("Select Team for Audit", team_df['TEAM_NAME'].unique(), key='audit_team')
        
        team_stats = team_df[team_df['TEAM_NAME'] == selected_team_audit].iloc[0]
        
        with col_metric:
             st.metric(
                 label="Net Rating",
                 value=f"{team_stats['NetRating']:.1f}",
                 delta=f"{team_stats['NetRating']:.1f}", # Just showing the value as delta too implies relative to 0?
                 delta_color="normal"
             )

        # Stylized Dataframe for Key Metrics
        # eFG% Critical (Highlight)
        # Using background gradient
        
        st.markdown("### League Overview")
        key_cols = ['TEAM_NAME', 'NetRating', 'eFG%', 'TOV%', 'ORB%', 'FTR', 'ORtg', 'DRtg']
        display_df = team_df[key_cols].set_index('TEAM_NAME')
        
        # Sort by Net Rating
        display_df = display_df.sort_values(by='NetRating', ascending=False)
        
        # Apply Gradients
        # NetRating: Red to Green (RdYlGn)
        # eFG%: Red to Green (RdYlGn) - High weight
        # TOV%: Green to Red (RdYlGn_r) - Lower is better
        # ORB%: Red to Green
        # FTR: Red to Green
        
        st.dataframe(
            display_df.style
            .format({
                'NetRating': '{:.1f}',
                'ORtg': '{:.1f}',
                'DRtg': '{:.1f}',
                'eFG%': '{:.1%}',
                'TOV%': '{:.1%}',
                'ORB%': '{:.1%}',
                'FTR': '{:.1%}'
            })
            .background_gradient(subset=['NetRating'], cmap='RdYlGn', vmin=-10, vmax=10)
            .background_gradient(subset=['eFG%'], cmap='RdYlGn') # eFG% critical
            .background_gradient(subset=['TOV%'], cmap='RdYlGn_r') # Invert for TOV
            .background_gradient(subset=['ORB%'], cmap='RdYlGn')
            .background_gradient(subset=['FTR'], cmap='RdYlGn')
        )
        
        # Four Factors Chart - Compact Layout
        st.subheader(f"Four Factors: {selected_team_audit}")
        
        col_chart, col_desc = st.columns([3, 2])
        
        with col_chart:
            league_avg = team_df.mean(numeric_only=True)
            factors = ['eFG%', 'TOV%', 'ORB%', 'FTR']
            team_vals = [team_stats.get(f, 0) for f in factors]
            league_vals = [league_avg.get(f, 0) for f in factors]
                
            # Reduced Height: figsize=(6, 3.5)
            fig, ax = plt.subplots(figsize=(6, 3.5))
            x = range(len(factors))
            width = 0.35
                
            bars1 = ax.bar([i - width/2 for i in x], team_vals, width, label=selected_team_audit, color='skyblue')
            bars2 = ax.bar([i + width/2 for i in x], league_vals, width, label='League Avg', color='gray', alpha=0.5)
            
            bars1[0].set_color('gold') # Highlight eFG%
            
            ax.set_xticks(x)
            ax.set_xticklabels(factors)
            ax.legend()
            ax.set_title("Four Factors Comparison")
            plt.tight_layout()
            
            st.pyplot(fig)
            
        with col_desc:
            st.markdown("""
            **Key Factors Analysis:**
            - **eFG% (40% Weight):** Effective Field Goal %. The most critical factor. Gold bar indicates team performance.
            - **TOV% (25% Weight):** Turnover %. Lower is better.
            - **ORB% (20% Weight):** Offensive Rebound %. Measures second chances.
            - **FTR (15% Weight):** Free Throw Rate. Ability to get to the line.
            """)
        
        # --- Drill Down: Roster Performance ---
        st.markdown("---")
        st.subheader(f"Roster Performance: {selected_team_audit}")
        
        if 'TEAM_ID' in team_stats:
            tid = team_stats['TEAM_ID']
            roster_df = utils.get_team_roster_stats(tid)
            
            if not roster_df.empty:
                roster_display = roster_df[['PLAYER_NAME', 'AGE', 'GP', 'PTS', 'REB', 'AST', 'TS%']].copy()
                roster_display.columns = ['Player', 'Age', 'GP', 'PPG', 'RPG', 'APG', 'TS%']
                roster_display = roster_display.sort_values(by='PPG', ascending=False)
                
                st.dataframe(
                    roster_display.style
                    .format({
                        'PPG': '{:.1f}',
                        'RPG': '{:.1f}',
                        'APG': '{:.1f}',
                        'TS%': '{:.1%}'
                    })
                    .background_gradient(subset=['PPG'], cmap='Reds')
                    .background_gradient(subset=['TS%'], cmap='Greens')
                    .background_gradient(subset=['RPG'], cmap='Blues')
                    .background_gradient(subset=['APG'], cmap='Oranges')
                )
            else:
                st.info("No roster data found.")
        else:
            st.error("Could not find Team ID to fetch roster.")

# --- TAB 2: Player Scouting ---
with tab2:
    st.header("Player Scouting")
    
    # Custom Data Uploader inside Tab or Sidebar? User asked Sidebar.
    st.sidebar.markdown("---")
    st.sidebar.header("Data Enrichment")
    uploaded_file = st.sidebar.file_uploader("Upload Custom Data (CSV/Excel)", type=['csv', 'xlsx'])
    
    if player_df.empty:
        st.warning("No player data available.")
    else:
        player_df = utils.calculate_ts_percent(player_df)
        player_df = utils.enrich_with_salary(player_df)
        
        # Merge Custom Data if present
        if uploaded_file is not None:
            try:
                if uploaded_file.name.endswith('.csv'):
                    custom_data = pd.read_csv(uploaded_file)
                else:
                    custom_data = pd.read_excel(uploaded_file)
                
                # Check for 'Player' column or similar
                # "Lógica: Si subo un archivo que contenga una columna "Player"..."
                merge_col = None
                for col in custom_data.columns:
                    if col.lower() in ['player', 'player_name', 'name']:
                        merge_col = col
                        break
                
                if merge_col:
                    st.sidebar.success(f"Merged on '{merge_col}'")
                    # Merge left on PLAYER_NAME
                    # Normalized merge?
                    # player_df uses 'PLAYER_NAME'
                    player_df = pd.merge(player_df, custom_data, left_on='PLAYER_NAME', right_on=merge_col, how='left')
                else:
                    st.sidebar.error("File must contain a 'Player' name column.")
            except Exception as e:
                st.sidebar.error(f"Error reading file: {e}")

        col1, col2 = st.columns(2)
        with col1:
            search_query = st.text_input("Search Player")
        with col2:
            role_filter = st.selectbox("Filter by Archetype", ["All", "Guard", "Wing", "Big"])
            
        # Advanced Filters
        with st.expander("Advanced Filters"):
            col_ad1, col_ad2, col_ad3 = st.columns(3)
            
            with col_ad1:
                # Team Filter
                teams_list = sorted(player_df['TEAM_ABBREVIATION'].unique()) if 'TEAM_ABBREVIATION' in player_df.columns else []
                selected_teams = st.multiselect("Filter by Team", teams_list)
                
            with col_ad2:
                # College Filter
                if 'COLLEGE' in player_df.columns:
                    colleges = sorted([str(x) for x in player_df['COLLEGE'].dropna().unique()])
                    selected_colleges = st.multiselect("Filter by College", colleges)
                else:
                    selected_colleges = []
                    
            with col_ad3:
                # Draft Year Filter
                if 'DRAFT_YEAR' in player_df.columns:
                    years = sorted([str(x) for x in player_df['DRAFT_YEAR'].dropna().unique()], reverse=True)
                    selected_years = st.multiselect("Filter by Draft Year", years)
                else:
                    selected_years = []
        
        filtered_df = player_df.copy()
        filtered_df = utils.filter_by_archetype(filtered_df, role_filter)
        
        # Apply Search
        if search_query:
            filtered_df = filtered_df[filtered_df['PLAYER_NAME'].str.contains(search_query, case=False)]
            
        # Apply Advanced Filters
        if selected_teams:
            filtered_df = filtered_df[filtered_df['TEAM_ABBREVIATION'].isin(selected_teams)]
            
        if selected_colleges and 'COLLEGE' in filtered_df.columns:
             # Convert to string just in case
             filtered_df = filtered_df[filtered_df['COLLEGE'].astype(str).isin(selected_colleges)]
             
        if selected_years and 'DRAFT_YEAR' in filtered_df.columns:
             filtered_df = filtered_df[filtered_df['DRAFT_YEAR'].astype(str).isin(selected_years)]
        
        # Base Columns
        base_cols = ['PLAYER_NAME', 'TEAM_ABBREVIATION', 'USG_PCT', 'TS%', 'GP', 'MIN', 'SALARY', 'CONTRACT_STATUS']
        
        # Add metadata cols if available
        if 'COLLEGE' in filtered_df.columns: base_cols.append('COLLEGE')
        if 'DRAFT_YEAR' in filtered_df.columns: base_cols.append('DRAFT_YEAR')
        
        # Add any extra columns from uploaded file?
        # Let's add them automatically if they are numeric or relevant?
        # User: "verlos junto a las estadísticas". 
        # Ideally we append ALL new columns from custom_data (minus the merge key)
        if uploaded_file is not None and merge_col:
             new_cols = [c for c in custom_data.columns if c != merge_col]
             base_cols += new_cols
        
        # Role Specific
        highlight_col = None
        if role_filter == 'Guard':
            base_cols += ['AST_TO', 'AST', 'TOV']
            highlight_col = 'AST_TO'
        elif role_filter == 'Big':
            base_cols += ['OREB', 'BLK']
            highlight_col = 'BLK' 
        elif role_filter == 'Wing':
            base_cols += ['FG3M', 'STL', 'REB']
            highlight_col = 'FG3M'
        
        final_cols = [c for c in base_cols if c in filtered_df.columns]
        
        if 'TS%' in final_cols:
             filtered_df = filtered_df.sort_values(by='TS%', ascending=False)
        
        styled_df = filtered_df[final_cols].style.format({
            'TS%': '{:.1%}',
            'USG_PCT': '{:.1%}',
            'AST_TO': '{:.2f}'
        })
        
        styled_df = styled_df.background_gradient(subset=['TS%'], cmap='Greens')
        
        if highlight_col and highlight_col in final_cols:
             styled_df = styled_df.background_gradient(subset=[highlight_col], cmap='Blues')
             
        st.dataframe(styled_df)
        
        # Scatter Plot: USG% vs TS% - Compact Layout
        st.subheader("Efficiency vs Volume (USG% vs TS%)")
        if 'USG_PCT' in filtered_df.columns and 'TS%' in filtered_df.columns:
            scatter_df = filtered_df[filtered_df['GP'] > 10]
            
            # Reduced Height: figsize=(8, 4) or similar
            fig_scat, ax_scat = plt.subplots(figsize=(8, 4))
            ax_scat.scatter(scatter_df['USG_PCT'], scatter_df['TS%'], alpha=0.6, c='blue', edgecolors='w')
            
            for i, row in scatter_df.head(5).iterrows():
                ax_scat.annotate(row['PLAYER_NAME'], (row['USG_PCT'], row['TS%']), fontsize=8)
                
            ax_scat.set_xlabel("Usage % (USG%)")
            ax_scat.set_ylabel("True Shooting % (TS%)")
            ax_scat.set_title(f"Accessing Market Opportunities ({role_filter})")
            ax_scat.grid(True, linestyle='--', alpha=0.3)
            
            st.pyplot(fig_scat)

