FROM intersystems/irishealth-community:latest-cd

ENV IRISINSTALLDIR=/usr/irissys
ENV PATH="${PATH}:${IRISINSTALLDIR}/bin"
ENV PYTHONPATH="${IRISINSTALLDIR}/lib/python"
ENV IRISNAMESPACE=USER
ENV IRISUSERNAME=SuperUser
ENV IRISPASSWORD=SYS

RUN echo 'alias python="irispython"' >> ~/.bashrc

RUN mkdir -p /home/irisowner/dev
WORKDIR /home/irisowner/dev
COPY . .

USER root

RUN mkdir -p /durable && \
    chown irisowner:irisowner /durable -R

USER irisowner

RUN iris start IRIS && \
    iris merge IRIS merge.cpf && \
    echo 'do ##class(Security.Users).UnExpireUserPasswords("*")' | iris session IRIS -U %SYS && \
    iris stop IRIS quietly

# Entrypoint (iris-main) si píše iris-main.log do aktuálního adresáře.
# /home/irisowner/dev je v compose bind-mount z hostitele a nemusí být
# zapisovatelný pro uid irisowner, proto startujeme z /home/irisowner.
WORKDIR /home/irisowner
