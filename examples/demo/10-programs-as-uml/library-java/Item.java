/** Something that can be lent. */
public abstract class Item implements Lendable {
    private final String title;
    protected boolean lent;

    protected Item(String title) {
        this.title = title;
    }

    public String title() {
        return title;
    }

    @Override
    public void lend() {
        lent = true;
    }

    public abstract int days();
}
