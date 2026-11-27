import Link from "next/link";

type Props = {
    children: React.ReactNode;
    className?: string;
    icon?: string;
    href?: string;
};

export default function Button({ children, className = "", icon, href }: Props) {
    const content = (
        <>
            {icon && <img src={icon} alt="" width={32} height={32} className="shrink-0" />}
            {children}
        </>
    );

    // Tailwind makes images block elements, which would put the icon above
    // the text - inline-flex keeps them on one row
    const classes = `wii-btn inline-flex items-center gap-2 ${className}`;

    // A link when it navigates, a button when it acts. Same styling either way.
    if (href) {
        return (
            <Link href={href} className={classes}>
                {content}
            </Link>
        );
    }

    return <button className={classes}>{content}</button>;
}