public class Book extends Item {
    private final int pages;

    public Book(String title, int pages) {
        super(title);
        this.pages = pages;
    }

    @Override
    public int days() {
        return pages > 300 ? 28 : 14;
    }
}
