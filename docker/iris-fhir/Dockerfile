# Pinnutá verze = latest-cd k 2026-11-18. Plovoucí tag by při rebuildu na serveru
# mohl stáhnout novější CD build s jiným chováním; záměrně měnit jen vědomě.
FROM intersystems/irishealth-community:2026.3

ENV IRISINSTALLDIR=/usr/irissys
ENV PATH="${PATH}:${IRISINSTALLDIR}/bin"
ENV PYTHONPATH="${IRISINSTALLDIR}/lib/python"
ENV IRISNAMESPACE=USER
ENV IRISUSERNAME=SuperUser
ENV IRISPASSWORD=SYS

RUN echo 'alias python="irispython"' >> ~/.bashrc

RUN mkdir -p /home/irisowner/dev
WORKDIR /home/irisowner/dev
# --chown: files from the host may be 600 (umask, rsync -a); irisowner must read merge.cpf/setup_fhir.py
COPY --chown=irisowner:irisowner . .

USER root

# setup_fhir.py also outside /home/irisowner/dev: compose bind-mounts the host directory over it
# and the host copy may not be readable for irisowner (start.sh / deploy-iris.sh use /opt).
RUN mkdir -p /durable && \
    chown irisowner:irisowner /durable -R && \
    cp /home/irisowner/dev/setup_fhir.py /opt/setup_fhir.py && chmod 644 /opt/setup_fhir.py

USER irisowner

RUN iris start IRIS && \
    iris merge IRIS merge.cpf && \
    echo 'do ##class(Security.Users).UnExpireUserPasswords("*")' | iris session IRIS -U %SYS && \
    iris stop IRIS quietly

# Entrypoint (iris-main) si píše iris-main.log do aktuálního adresáře.
# /home/irisowner/dev je v compose bind-mount z hostitele a nemusí být
# zapisovatelný pro uid irisowner, proto startujeme z /home/irisowner.
WORKDIR /home/irisowner
