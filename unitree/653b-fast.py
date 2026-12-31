def play(e):
 P=[[((ord(c)+27)%256-128)*.014 for c in'ǆƫxƤsUƝƑǈƱ_ƋuDƘƎ|ƄƮkbLYrwƋǇifTVwZ2S<ęS>9]0a@ĕq-!:.=^QU782=%vce,5nƊng%UJYzƅPr5XrVC<7/827;SD=516DB4KtƂ`_dEBGxƂfaD;Ɓ4);X-1FƁ1&@S"/43+IPCVA@D1ESEN7?Ǉƚƞƙ|gwƑǇƛƛƈdhxƋ|ſbjw[bLxƃbWtZpC^ 55PG7V?Ĝ8/C30O,"D?=`HbĞ"C?3thdƐ~`ƎƣƟƖbƅsYƇƕƨƌxfFgeq}ƅpvEwUjƉƈeO=ǹE?[?8Q=ǹcFa44K.5IL@K<RC5P@ĒY4%4$ě%EǲǿĞ0 ĝǳ:Ǯǽ/c]";AI88Up DEUCƝƊqƗuqƢƎƖƂmƨvgƧƇR0viX?![g7vƈc4ĕbĊfohq#ǦĂĄhqkƏČǩǮ'[i::16]]for i in range(16)]
 return[P[t//6%8]for t in range(int((((e[3]+1j*e[4])**1e-6).imag*-15278875-139.94*e[2]+18.299)%48),144)],[P[8+t*8//30]for t in range(30)]
