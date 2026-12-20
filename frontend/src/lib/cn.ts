export function cn(...inputs: Array<string | false | null | undefined>): string {
  const classes: string[] = [];
  for (const input of inputs) {
    if (typeof input === 'string' && input.trim().length > 0) {
      classes.push(input.trim());
    }
  }
  return classes.join(' ');
}
