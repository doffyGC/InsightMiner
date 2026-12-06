/** The dashed tear line of a ticket, with the two punched notches at its ends. */
export function Perforation() {
  return (
    <div className="relative h-px" aria-hidden>
      <div className="perforation-x mx-4 h-px" />
      <span className="absolute top-1/2 -left-[10px] size-5 -translate-y-1/2 rounded-full bg-background" />
      <span className="absolute top-1/2 -right-[10px] size-5 -translate-y-1/2 rounded-full bg-background" />
    </div>
  )
}
