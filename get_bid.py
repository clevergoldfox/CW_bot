import requests
from bs4 import BeautifulSoup
def get_bid(id):
    print(id)
    url = "https://crowdworks.jp/public/jobs/" + str(id)
    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    res = requests.get(url, headers=headers)
    res.raise_for_status()

    soup = BeautifulSoup(res.text, "html.parser")
    desc_td = soup.select_one("td.confirm_outside_link")
    job_description = desc_td.get_text(separator="\n", strip=True)

    return job_description

# if __name__ == "__main__":
#     get_bid(12902646)