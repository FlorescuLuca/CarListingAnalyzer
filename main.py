from crawler import crawl_all_pages
from scraper import scrape_links
from storage import store_data
from link_storage import mark_completed_links, add_pending_links, load_pending_links, save_failed_links
from config import CHUNK_SIZE

def print_time(time):
    if (time / 3600) > 1:
        hrs = time / 3600
        mins = (hrs % 1)  * 60
        print(f"Estimated: {int(hrs)} hrs,  {int(mins)} mins")
    elif (time / 60) > 1:
        mins = time / 60
        print(f"Estimated: {int(mins)} mins")
    else:
        print(f"Estimated: {time} sec")
    return


def split_into_chunks(items:list, chunk_size:int) -> list[list]:
    return [items[i:i + chunk_size] for i in range(0, len(items), chunk_size)]

def main(): ##TO DO: make ability to select crawl/scrape/both
    discovered_links = crawl_all_pages()
    add_pending_links(discovered_links)

    new_links = load_pending_links()
    lists = split_into_chunks(new_links, CHUNK_SIZE)

    total = len(lists)
    attempted = 0

    for batch_number, batch in enumerate(lists, start = 1):
        if not batch:
            print("No links to scrape")
            return
        else:
            attempted += len(batch)
            
            cars, failed_links, time_elapsed = scrape_links(batch)
            save_failed_links(failed_links)
            
            estimated = time_elapsed * (total - batch_number)

            successful = len(cars)

            print(f"Batch {batch_number}/{total}")
            print(f"Attempted {attempted}/{len(new_links)} links")
            print(f"Valid listings in this batch: {successful}")
            print(f"{time_elapsed:.2f}s/Batch")
            print_time(estimated)

            store_data(cars)
            used_links = [car.url for car in cars]
            mark_completed_links(used_links)

if __name__ == "__main__":
    main()