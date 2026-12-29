import java.util.ArrayList;
import java.util.List;

public class Library {
    private final List<Item> items = new ArrayList<>();

    public void add(Item item) {
        items.add(item);
    }

    public static void main(String[] args) {
        Library library = new Library();
        library.add(new Book("The Long Way", 412));
        for (Item item : library.items) {
            item.lend();
            System.out.println(item.title() + ": " + item.days() + " days");
        }
    }
}
