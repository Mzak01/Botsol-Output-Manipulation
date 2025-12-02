import pandas as pd
import os
import re

# -- Get file and validate
csv_path = input("Enter the path to the Botsol .csv file: ").strip()
cp_csv_path = input("Enter the path to the Customers/Prospects .csv file: ").strip()

if not os.path.isfile(csv_path):
    raise FileNotFoundError(f"The file '{csv_path}' does not exist.")

if not os.path.isfile(cp_csv_path):
    raise FileNotFoundError(f"The file '{cp_csv_path}' does not exist.")

# -- User import zips
def get_zips():
    zip_input = input("Enter zip codes separated by commas (e.g., 60563, 60611): ")
    return [z.strip() for z in zip_input.split(',') if z.strip()]
zip_codes = get_zips()

# -- Normalize user zip codes (keep only 5-digit numbers)
zip_codes = [re.sub(r'\D', '', z)[:5] for z in zip_codes if re.sub(r'\D', '', z)]

# -- Email Cleanup func
def email_cleanup(email):
    if pd.isna(email) or not str(email).strip():
        return ''
    email = str(email).split(',')[0].strip()
    lowered = email.lower()
    if re.search(r"[;:<>()'\"{}\[\]<>#&*~â]", email) or '.webp' in lowered or '.svg' in lowered:
        return ''
    return email

# -- State abbreviations
state_abbrs = [
    'AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'FL', 'GA', 'HI', 'ID', 'IL', 'IN', 'IA',
    'KS', 'KY', 'LA', 'ME', 'MD', 'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ',
    'NM', 'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'RI', 'SC', 'SD', 'TN', 'TX', 'UT', 'VT',
    'VA', 'WA', 'WV', 'WI', 'WY'
]

# -- Columns to remove
remove_cols = [
    "Full_Address", "Plus_Code", "Twitter", "Instagram", "Youtube", "LinkedIn", "Tiktok", "Pinterest", "GooglePlus",
    "5_Stars", "4_Stars", "3_Stars", "2_Stars", "1_Stars", "Sub_Title", "Pricing", "Description", "Amenities",
    "Summary", "Hours_Info", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    "External_Urls", "Photo_Tags", "Menu_Url", "Services", "Located_in", "Attributes"
]

# -- Load botsol and cp data
botsol_df = pd.read_csv(csv_path, skiprows=1)
print("Columns in botsol_df:", botsol_df.columns.tolist())
botsol_df.columns = botsol_df.columns.str.strip() 
botsol_df.drop(columns=[col for col in remove_cols if col in botsol_df.columns], inplace=True, errors='ignore')

try:
    cp_df = pd.read_csv(cp_csv_path, encoding='utf-8')
except UnicodeDecodeError:
    cp_df = pd.read_csv(cp_csv_path, encoding='latin1')
cp_df.columns = cp_df.columns.str.strip()
print("Columns in cp_df:", cp_df.columns.tolist())

# -- Normalize botsol ZIPs to 5 digits
botsol_df['Zip'] = botsol_df['Zip'].astype(str).str.extract(r'(\d{5})')[0]

print("Normalized ZIPs from user input:", zip_codes)
print("Sample ZIPs from Botsol file:", botsol_df['Zip'].dropna().unique()[:10])

# -- Filter by zip codes
df_filtered = botsol_df[botsol_df['Zip'].isin(zip_codes)]
print(f"Rows after zip code filtering: {len(df_filtered)}")

# -- Remove duplicates
df_filtered.columns = df_filtered.columns.str.strip()
before_cleanup = len(df_filtered)
df_filtered = df_filtered.drop_duplicates(subset=['Name', 'Zip', 'Phone'], keep='first')
after_cleanup = len(df_filtered)
print(f"Cleanup Removed {before_cleanup - after_cleanup} duplicate rows based on Name, Zip, and Phone.\n{after_cleanup} rows remain")

# -- Proceed only if data remains
if df_filtered.empty:
    print("No rows match the zip code or filtering criteria. Exiting script.")
    exit()

# -- Clean Hours, Email, Keyword, Verification
df_filtered['Verification_Text'] = df_filtered['Verification_Text'].fillna('').astype(str).str.strip()
df_filtered['Hours'] = df_filtered['Hours'].fillna('').astype(str).str.strip()
df_filtered['Keyword'] = df_filtered['Keyword'].fillna('').astype(str).str.strip()

df_filtered['Verification_Text'] = df_filtered.apply(   
    lambda row: "No" if row['Verification_Text'] == '' else ("Yes" if row['Keyword'] else ""),
    axis=1
)

df_filtered['Hours'] = df_filtered.apply(   
    lambda row: "No" if not row['Hours'] else (
        "No" if ". hide open hours for the week" not in row['Hours'].lower() and row['Keyword'] else "Yes"
    ),
    axis=1
)

df_filtered['Email'] = df_filtered['Email'].apply(email_cleanup)

# -- Keyword split
keyword_split = df_filtered['Keyword'].str.split(',', n=1, expand=True)
keyword_split.columns = ['Keyword_Market', 'Keyword_Import']
keyword_split['Keyword_Market'] = keyword_split['Keyword_Market'].str.strip()
keyword_split['Keyword_Import'] = keyword_split['Keyword_Import'].fillna('').str.strip()

keyword_index = df_filtered.columns.get_loc('Keyword')
df_filtered.drop(columns=['Keyword'], inplace=True)
pattern = r'^(' + '|'.join(state_abbrs) + r')\s+'

df_filtered.insert(keyword_index, 'Keyword_Market', keyword_split['Keyword_Market'])
df_filtered.insert(keyword_index + 1, 'Keyword_Import', keyword_split['Keyword_Import'])
df_filtered['Keyword_Import'] = df_filtered['Keyword_Import'].str.replace(pattern, '', regex=True).str.strip()

# -- Phone number cleanup
df_filtered['Phone'] = df_filtered['Phone'].astype(str).str.replace(r'\D', '', regex=True)

# -- Filter against customer/prospect list
cp_df['Name'] = cp_df['Name'].astype(str).str.strip()
cp_df['Office Phone'] = cp_df['Office Phone'].astype(str).str.replace(r'\D', '', regex=True)
cp_df['Physical Postal Code'] = cp_df['Physical Postal Code'].astype(str).str.strip()

cp_pair = set(zip(cp_df['Office Phone'], cp_df['Physical Postal Code']))

before_cp_filter = len(df_filtered)
df_filtered = df_filtered[~df_filtered.apply(
    lambda row: (row['Phone'], row['Zip']) in cp_pair, axis=1
)]
after_cp_filter = len(df_filtered)
print(f"Removed {before_cp_filter - after_cp_filter} rows found in existing customer/prospect list.")

cp_name_zip_pair = set(zip(cp_df['Name'], cp_df['Physical Postal Code']))

before_name_zip_filter = len(df_filtered)
df_filtered = df_filtered[~df_filtered.apply(
    lambda row: (row['Name'], row['Zip']) in cp_name_zip_pair, axis=1
)]
after_name_zip_filter = len(df_filtered)
print(f"Removed {before_name_zip_filter - after_name_zip_filter} rows found in existing customer/prospect list by name and zip.")

# -- Copy and insert address columns
copy_address_col = ['Street_Address', 'City', 'State', 'Zip']
copy_address_col = [col for col in copy_address_col if col in df_filtered.columns]

zip_index = df_filtered.columns.get_loc('Zip')
copied_addr_col = [col + '_Copy' for col in copy_address_col]

for i, col in enumerate(copy_address_col):
    df_filtered.insert(zip_index + 1 + i, copied_addr_col[i], df_filtered[col])

# -- Rename Columns
df_filtered.rename(columns={'Keyword_Import': 'Keyword'}, inplace=True)
df_filtered.rename(columns={'Street_Address': 'Billing Street'}, inplace=True)
df_filtered.rename(columns={'City': 'Billing City'}, inplace=True)
df_filtered.rename(columns={'State': 'Billing State'}, inplace=True)
df_filtered.rename(columns={'Zip': 'Billing Postal Code'}, inplace=True)
df_filtered.rename(columns={'Street_Address_Copy': 'Physical Street'}, inplace=True)
df_filtered.rename(columns={'City_Copy': 'Physical City'}, inplace=True)
df_filtered.rename(columns={'State_Copy': 'Physical State'}, inplace=True)
df_filtered.rename(columns={'Zip_Copy': 'Physical Postal Code'}, inplace=True)
df_filtered.rename(columns={'Phone': 'Office Phone'}, inplace=True)
df_filtered.rename(columns={'Email': 'Email Address'}, inplace=True)
df_filtered.rename(columns={'Lat': 'Latitude'}, inplace=True)
df_filtered.rename(columns={'Lng': 'Longitude'}, inplace=True)
df_filtered.rename(columns={'Verification_Text': 'Verification of Site'}, inplace=True)
df_filtered.rename(columns={'Category': 'Digital Placement Category'}, inplace=True)
df_filtered.rename(columns={'Rating': 'Beginning Google Star Rating'}, inplace=True)
df_filtered.rename(columns={'Reviews': 'Beginning # of Google Reviews'}, inplace=True)
df_filtered.rename(columns={'Top_Image_URL': 'Top Image Link'}, inplace=True)
df_filtered.rename(columns={'Hours': 'Hours on Listing'}, inplace=True)
df_filtered.rename(columns={'URL': 'Google URL'}, inplace=True)

# -- Drop and insert final columns
col_import_cleanup = ['id', 'Keyword_Market', 'Position', 'SStatus']
df_filtered.drop(columns=[col for col in col_import_cleanup if col in df_filtered.columns], inplace=True)

google_url_index = df_filtered.columns.get_loc('Google URL')
df_filtered.insert(google_url_index + 1, 'Assigned User Name', 'Admin Administrator')
df_filtered.insert(google_url_index + 2, 'Prospect Source', 'Botsol')

# -- Cleanup Unnamed
df_filtered = df_filtered.loc[:, ~df_filtered.columns.str.startswith('Unnamed')]

# -- Save
output_path = "filtered_botsol_output.csv"
df_filtered.to_csv(output_path, index=False)
print(f"\nFiltered file saved as: {output_path}")
