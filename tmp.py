def extract_location(text : str) -> list[str]: ##kinda glitchy, saved for later
    if "Bucuresti" in text:
        city = "Bucuresti"
        county = "Ilfov"
        return [city, county]
    
    elif "Ilfov" in text:
        parts = text.split(",", maxsplit=1)
        city = parts[1]
        county = parts[0]
        return [city, county]
        
    elif "Romania" not in text:
        parts = text.split(",", maxsplit=1)
        city = parts[0].strip()
        county = parts[1].replace("Judet", "").strip()
        return [city, county]

    reversed_text = text[::-1]
    parts = reversed_text.split(",", maxsplit=1)

    reversed_county = parts[0].split("(", maxsplit=1)[1]
    county = reversed_county[::-1].replace("Judet", "").strip()

    reversed_city_part = parts[1]
    reversed_city = re.split(r"\d+", reversed_city_part, maxsplit=1)[0]
    city = reversed_city[::-1].strip()

    return [city, county]



    #find location
    elements = soup.select("p.flex.items-center")

    for element in elements:
        text = clean_text(element.get_text(" ",strip=True))
        if "Judet" in text or "Sector" in text:
            location = extract_location(text)

    car["city"] = location[0]
    car["county"] = location[1]